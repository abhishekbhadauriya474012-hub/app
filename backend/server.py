from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, EmailStr, Field
from starlette.middleware.cors import CORSMiddleware

from tryon_routes import create_tryon_router
from gemini_service import (
    decode_image_base64,
    demo_skin_analysis,
    gemini_configured,
    run_gemini,
    run_gemini_look_generation,
    run_skin_intelligence,
    sanitize_skin_analysis,
    scrub_medical_terms,
)
from product_catalog_service import get_product_catalog_service
from dermatologist_service import get_dermatologist_service, DERMATOLOGY_DISCLAIMER
from affiliate_service import AFFILIATE_DISCLOSURE, resolve_product_link
from personalization_service import (
    build_personalization_context,
    format_gemini_context_prompt,
    get_full_profile,
    reset_personalization_data,
)

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
try:
    from pymongo import MongoClient
    _test_client = MongoClient(mongo_url, serverSelectionTimeoutMS=1000)
    _test_client.admin.command("ping")
    client = AsyncIOMotorClient(mongo_url)
except Exception:
    from mongomock_motor import AsyncMongoMockClient
    client = AsyncMongoMockClient()

db = client[os.environ.get("DB_NAME", "test_database")]

JWT_SECRET = os.getenv("JWT_SECRET", "vybe-local-secret-change-in-production")
TOKEN_HOURS = 24 * 30

app = FastAPI(title="VYBE API", version="1.0.0")
api_router = APIRouter(prefix="/api")
security = HTTPBearer(auto_error=False)
logger = logging.getLogger("vybe")
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

DEMO_PROFILE: Dict[str, Any] = {
    "name": "Abhishek",
    "age": 21,
    "gender": "Male",
    "height_cm": 180,
    "weight_kg": 72,
    "activity_level": "Moderately Active",
    "goal": "Fat Loss",
    "nutrition_target_mode": "ai_recommended",
    "custom_calorie_target": None,
    "custom_protein_g": None,
    "custom_carbs_g": None,
    "custom_fat_g": None,
    "hair_length": "Long",
    "hair_type": "Straight",
    "hair_texture": "Straight",
    "hair_thickness": "Thick",
    "styles": ["Oversized", "Streetwear"],
    "preferred_styles": ["Oversized", "Streetwear"],
    "preferred_colors": ["Black", "Charcoal", "Olive", "Cool White"],
    "preferred_fit": "Relaxed, not extremely baggy",
    "preferred_occasions": ["College", "Casual", "Date"],
    "fashion_budget": "mid_range",
    "preferred_fashion_brands": ["Uniqlo", "Zara", "H&M"],
    "avoided_styles": ["Ultra-skinny", "Formal Suiting"],
    "style_note": "I like oversized clothes but I don't want extremely baggy outfits.",
    "appearance_preferences": "Keep my hair long with a clean, textured shape.",
    "hairstyle_preference": "Long hair wolf cut with textured layers",
    "hairstyle_result": "Customized Long Wolf Cut",
    "skin_type": "Combination",
    "skin_tone": "Medium",
    "undertone": "Warm",
    "likes": ["Layered cuts", "Earth tones", "Minimalist skincare"],
    "dislikes": ["Harsh chemical fragrance", "Skinny fit jeans"],
    "preferred_budget": "mid_range",
    "preferred_brands": ["Minimalist", "Cetaphil", "Dot & Key", "Uniqlo"],
    "avoided_products_or_ingredients": [],
    "fitness_preferences": ["High Protein", "Strength Training"],
    "personalization_enabled": True,
    "skincare_preferences": {
        "budget": "budget",
        "fragrance_preference": "fragrance_free",
        "routine_complexity": "balanced",
        "preferred_brands": ["Minimalist", "Cetaphil", "Dot & Key"],
        "avoided_ingredients": [],
    },
}


class RegisterInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=2, max_length=60)


class LoginInput(BaseModel):
    email: EmailStr
    password: str


class SkincarePreferencesInput(BaseModel):
    budget: Optional[str] = "any"
    fragrance_preference: Optional[str] = "no_preference"
    routine_complexity: Optional[str] = "balanced"
    preferred_brands: Optional[List[str]] = Field(default_factory=list)
    avoided_ingredients: Optional[List[str]] = Field(default_factory=list)


class NutritionTargetInput(BaseModel):
    nutrition_target_mode: Optional[str] = Field(None, pattern=r"^(ai_recommended|custom)$")
    custom_calorie_target: Optional[float] = Field(None, ge=1000, le=6000)
    custom_protein_g: Optional[float] = Field(None, ge=0, le=500)
    custom_carbs_g: Optional[float] = Field(None, ge=0, le=800)
    custom_fat_g: Optional[float] = Field(None, ge=0, le=300)


class PersonalizationInput(BaseModel):
    personalization_enabled: Optional[bool] = None
    likes: Optional[List[str]] = None
    dislikes: Optional[List[str]] = None
    preferred_budget: Optional[str] = None
    preferred_brands: Optional[List[str]] = None
    avoided_products_or_ingredients: Optional[List[str]] = None
    skincare_preferences: Optional[SkincarePreferencesInput] = None
    preferred_styles: Optional[List[str]] = None
    preferred_colors: Optional[List[str]] = None
    preferred_fit: Optional[str] = None
    preferred_occasions: Optional[List[str]] = None
    fashion_budget: Optional[str] = None
    preferred_fashion_brands: Optional[List[str]] = None
    avoided_styles: Optional[List[str]] = None
    style_note: Optional[str] = None
    appearance_preferences: Optional[str] = None
    hairstyle_preference: Optional[str] = None
    fitness_preferences: Optional[List[str]] = None
    nutrition_target_mode: Optional[str] = Field(None, pattern=r"^(ai_recommended|custom)$")
    custom_calorie_target: Optional[float] = Field(None, ge=1000, le=6000)
    custom_protein_g: Optional[float] = Field(None, ge=0, le=500)
    custom_carbs_g: Optional[float] = Field(None, ge=0, le=800)
    custom_fat_g: Optional[float] = Field(None, ge=0, le=300)


class ProfileInput(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=13, le=100)
    gender: Optional[str] = None
    height_cm: Optional[float] = Field(default=None, ge=100, le=250)
    weight_kg: Optional[float] = Field(default=None, ge=30, le=300)
    activity_level: Optional[str] = None
    goal: Optional[str] = None
    nutrition_target_mode: Optional[str] = Field(None, pattern=r"^(ai_recommended|custom)$")
    custom_calorie_target: Optional[float] = Field(None, ge=1000, le=6000)
    custom_protein_g: Optional[float] = Field(None, ge=0, le=500)
    custom_carbs_g: Optional[float] = Field(None, ge=0, le=800)
    custom_fat_g: Optional[float] = Field(None, ge=0, le=300)
    hair_length: Optional[str] = None
    hair_type: Optional[str] = None
    hair_texture: Optional[str] = None
    hair_thickness: Optional[str] = None
    styles: Optional[List[str]] = None
    preferred_styles: Optional[List[str]] = None
    preferred_colors: Optional[List[str]] = None
    preferred_fit: Optional[str] = None
    preferred_occasions: Optional[List[str]] = None
    fashion_budget: Optional[str] = None
    preferred_fashion_brands: Optional[List[str]] = None
    avoided_styles: Optional[List[str]] = None
    style_note: Optional[str] = None
    appearance_preferences: Optional[str] = None
    hairstyle_preference: Optional[str] = None
    hairstyle_result: Optional[str] = None
    skin_type: Optional[str] = None
    skin_tone: Optional[str] = None
    undertone: Optional[str] = None
    likes: Optional[List[str]] = None
    dislikes: Optional[List[str]] = None
    preferred_budget: Optional[str] = None
    preferred_brands: Optional[List[str]] = None
    avoided_products_or_ingredients: Optional[List[str]] = None
    personalization_enabled: Optional[bool] = None
    fitness_preferences: Optional[List[str]] = None
    calorie_target: Optional[float] = None
    macro_targets: Optional[Dict[str, Any]] = None
    skincare_preferences: Optional[SkincarePreferencesInput] = None


class WeightLogInput(BaseModel):
    weight_kg: float = Field(gt=20, lt=400)
    logged_date: Optional[str] = None


class AppearanceInput(BaseModel):
    image_base64: Optional[str] = None


FaceAnalyzeInput = AppearanceInput



class HairstyleInput(BaseModel):
    preference: str = Field(min_length=2, max_length=500)


class HairstyleLookInput(BaseModel):
    user_image_base64: Optional[str] = None
    preference: str = Field(min_length=2, max_length=500)
    reference_image_base64: Optional[str] = None
    face_shape: Optional[str] = None
    gender: Optional[str] = None


class FashionInput(BaseModel):
    styles: List[str] = Field(default_factory=list)
    style: Optional[str] = None
    style_note: str = ""
    occasion: str = "College"

    def model_post_init(self, __context: Any) -> None:
        if self.style and not self.styles:
            self.styles = [self.style]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def user_public(user: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": user["id"], "email": user["email"], "name": user.get("name", ""), "is_demo": bool(user.get("is_demo", False))}


def create_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def hairstyle_media_token(user_id: str, look_id: str) -> str:
    payload = {"sub": user_id, "look": look_id, "kind": "hairstyle-look", "exp": datetime.now(timezone.utc) + timedelta(hours=24 * 7)}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")



async def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
        user_id = payload.get("sub")
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Your session has expired") from exc
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Account not found")
    return user


async def get_profile(user_id: str) -> Optional[Dict[str, Any]]:
    return await db.profiles.find_one({"user_id": user_id}, {"_id": 0})


def profile_with_defaults(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    result = dict(DEMO_PROFILE)
    if profile:
        result.update({key: value for key, value in profile.items() if key != "user_id"})
    return result


def fitness_calculations(profile: Dict[str, Any]) -> Dict[str, Any]:
    weight = float(profile.get("weight_kg") or 72)
    height = float(profile.get("height_cm") or 180)
    age = int(profile.get("age") or 21)
    gender = str(profile.get("gender") or "Male").lower()
    activity = str(profile.get("activity_level") or "Moderately Active")
    goal = str(profile.get("goal") or "Fat Loss")
    activity_multipliers = {
        "Sedentary": 1.2,
        "Lightly Active": 1.375,
        "Moderately Active": 1.55,
        "Very Active": 1.725,
        "Extremely Active": 1.9,
    }
    sex_adjustment = 5 if gender == "male" else -161 if gender == "female" else -78
    bmr = (10 * weight) + (6.25 * height) - (5 * age) + sex_adjustment
    maintenance = bmr * activity_multipliers.get(activity, 1.55)
    goal_adjustment = -350 if goal == "Fat Loss" else 300 if goal == "Weight Gain" else 0
    ai_calories = max(1200 if gender == "female" else 1500, maintenance + goal_adjustment)
    ai_protein = max(80, weight * (2.0 if goal == "Fat Loss" else 1.7))
    ai_fat = max(40, weight * 0.8)
    ai_carbs = max(80, (ai_calories - (ai_protein * 4) - (ai_fat * 9)) / 4)
    water = max(2.2, weight * 0.035)

    mode = str(profile.get("nutrition_target_mode") or "ai_recommended")
    custom_calories = profile.get("custom_calorie_target")
    custom_protein = profile.get("custom_protein_g")
    custom_carbs = profile.get("custom_carbs_g")
    custom_fat = profile.get("custom_fat_g")

    has_custom_targets = any(x is not None for x in (custom_calories, custom_protein, custom_carbs, custom_fat))

    if mode == "custom" and custom_calories is not None:
        active_calories = round(float(custom_calories))
        active_protein = round(float(custom_protein or 0))
        active_carbs = round(float(custom_carbs or 0))
        active_fat = round(float(custom_fat or 0))
        active_source = "custom"
    else:
        active_calories = round(ai_calories)
        active_protein = round(ai_protein)
        active_carbs = round(ai_carbs)
        active_fat = round(ai_fat)
        active_source = "ai_recommended"
        mode = "ai_recommended" if mode != "custom" else "custom"

    macro_derived_calories = round((active_protein * 4) + (active_carbs * 4) + (active_fat * 9))
    macro_difference = round(abs(macro_derived_calories - active_calories))
    has_macro_warning = False
    macro_warning_message = None

    if active_source == "custom":
        if macro_difference > 150 or (active_calories > 0 and (macro_difference / active_calories) > 0.08):
            has_macro_warning = True
            macro_warning_message = (
                f"Your macro targets add up to approximately {macro_derived_calories:,} kcal, "
                f"while your calorie target is {active_calories:,} kcal. Consider adjusting your macros."
            )

    return {
        # Active values (preserves backward compatibility)
        "bmi": round(weight / ((height / 100) ** 2), 1),
        "bmr": round(bmr),
        "maintenance_calories": round(maintenance),
        "calories": active_calories,
        "protein_g": active_protein,
        "carbs_g": active_carbs,
        "fat_g": active_fat,
        "water_l": round(water, 1),
        "goal": goal,
        "activity_level": activity,
        "estimated": True,
        # Nutrition Target Control system fields
        "nutrition_target_mode": mode,
        "active_source": active_source,
        "active_targets": {
            "calories": active_calories,
            "protein_g": active_protein,
            "carbs_g": active_carbs,
            "fat_g": active_fat,
            "source": active_source,
        },
        "ai_recommended_targets": {
            "calories": round(ai_calories),
            "protein_g": round(ai_protein),
            "carbs_g": round(ai_carbs),
            "fat_g": round(ai_fat),
            "bmr": round(bmr),
            "maintenance_calories": round(maintenance),
            "water_l": round(water, 1),
        },
        "custom_targets": {
            "calories": float(custom_calories) if custom_calories is not None else None,
            "protein_g": float(custom_protein) if custom_protein is not None else None,
            "carbs_g": float(custom_carbs) if custom_carbs is not None else None,
            "fat_g": float(custom_fat) if custom_fat is not None else None,
        } if has_custom_targets else None,
        "macro_calories": macro_derived_calories,
        "macro_difference": macro_difference,
        "has_macro_warning": has_macro_warning,
        "macro_warning_message": macro_warning_message,
        "disclaimer": "Nutrition targets are estimates for fitness planning and are not medical advice.",
    }


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    def _coerce(value: Any) -> Optional[Dict[str, Any]]:
        if isinstance(value, dict):
            return value
        if isinstance(value, list):
            for item in value:
                coerced = _coerce(item)
                if coerced is not None:
                    return coerced
        return None

    if not text:
        return None
    try:
        return _coerce(json.loads(text))
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            return _coerce(json.loads(match.group(0)))
        except json.JSONDecodeError:
            pass
    return None


async def run_ai(prompt: str, image_base64: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Google Gemini AI boundary for VYBE. Any provider failure or missing key safely returns None, triggering DEMO MODE."""
    try:
        return await run_gemini(prompt=prompt, image_base64=image_base64)
    except Exception as exc:  # AI is an enhancement; core app must keep working.
        logger.warning("Gemini AI unavailable, using demo mode: %s", exc)
        return None


def appearance_demo(profile: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "face_shape": "Oblong",
        "skin_type": "Combination",
        "hair_texture": profile.get("hair_type", "Straight"),
        "hair_thickness": profile.get("hair_thickness", "Thick"),
        "hair_length": profile.get("hair_length", "Long"),
        "visible_concerns": ["Mild oiliness", "Uneven-looking texture"],
        "care": [
            {"title": "Gentle Cleanser", "detail": "Keep your skin clean"},
            {"title": "Moisturizer", "detail": "Maintain hydration"},
            {"title": "Sunscreen", "detail": "Protect from UV rays"},
        ],
    }


def sanitize_appearance(data: Any, profile: Dict[str, Any]) -> Dict[str, Any]:
    fallback = appearance_demo(profile)
    if not isinstance(data, dict):
        data = {}
    merged = {**fallback, **{key: value for key, value in data.items() if key in fallback}}
    concerns = merged.get("visible_concerns", fallback["visible_concerns"])
    if isinstance(concerns, str):
        concerns = [concerns]
    elif not isinstance(concerns, list):
        concerns = fallback["visible_concerns"]
    unsafe = re.compile(r"\b(acne|eczema|rosacea|dermatitis)\b", flags=re.IGNORECASE)
    merged["visible_concerns"] = [unsafe.sub("visible blemishes", str(item)) for item in concerns[:4] if item]
    care = merged.get("care", fallback["care"])
    if not isinstance(care, list) or not care:
        care = fallback["care"]
    clean_care: List[Dict[str, str]] = []
    for item in care[:3]:
        if isinstance(item, dict):
            clean_care.append({"title": str(item.get("title") or "Skincare"), "detail": str(item.get("detail") or "Everyday care")})
        else:
            clean_care.append({"title": str(item), "detail": "Everyday care"})
    merged["care"] = clean_care
    for key in ("face_shape", "skin_type", "hair_texture", "hair_thickness", "hair_length"):
        merged[key] = str(merged.get(key) or fallback[key])
    return merged


async def auth_response(user: Dict[str, Any]) -> Dict[str, Any]:
    profile = await get_profile(user["id"])
    return {"token": create_token(user["id"]), "user": user_public(user), "profile": profile}


@api_router.get("/")
async def root() -> Dict[str, str]:
    return {"message": "VYBE API", "status": "ok"}


@api_router.get("/health")
async def api_health() -> Dict[str, str]:
    return {"status": "ok", "service": "vybe-backend"}


@app.get("/health")
@app.get("/api/health")
async def health_check() -> Dict[str, str]:
    return {"status": "ok", "service": "vybe-backend"}


@api_router.post("/auth/register")
async def register(payload: RegisterInput) -> Dict[str, Any]:
    email = payload.email.lower().strip()
    if await db.users.find_one({"email": email}, {"_id": 0}):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = {
        "id": str(uuid.uuid4()),
        "email": email,
        "name": payload.name.strip(),
        "password_hash": bcrypt.hashpw(payload.password.encode(), bcrypt.gensalt()).decode(),
        "created_at": now_iso(),
    }
    await db.users.insert_one(user)
    await db.profiles.insert_one({"user_id": user["id"], "name": user["name"], "created_at": now_iso()})
    return await auth_response(user)


@api_router.post("/auth/login")
async def login(payload: LoginInput) -> Dict[str, Any]:
    user = await db.users.find_one({"email": payload.email.lower().strip()}, {"_id": 0})
    if not user or not bcrypt.checkpw(payload.password.encode(), user.get("password_hash", "").encode()):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return await auth_response(user)


@api_router.post("/auth/demo")
async def demo_login() -> Dict[str, Any]:
    email = "demo@vybe.app"
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user:
        user = {
            "id": str(uuid.uuid4()),
            "email": email,
            "name": "Abhishek",
            "password_hash": bcrypt.hashpw(b"DemoVYBE2026!", bcrypt.gensalt()).decode(),
            "created_at": now_iso(),
            "is_demo": True,
        }
        await db.users.insert_one(user)
    await db.profiles.update_one({"user_id": user["id"]}, {"$set": {**DEMO_PROFILE, "user_id": user["id"], "updated_at": now_iso()}}, upsert=True)
    return await auth_response(user)


@api_router.get("/me")
async def me(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    return {"user": user_public(user), "profile": await get_profile(user["id"])}


@api_router.get("/profile")
async def get_profile_endpoint(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    full_profile = await get_full_profile(user["id"], db)
    raw_profile = await get_profile(user["id"])
    return {
        "user": user_public(user),
        "profile": raw_profile or {},
        "full_profile": full_profile,
        "fitness": fitness_calculations(profile_with_defaults(raw_profile)),
    }


@api_router.put("/profile")
async def update_profile(payload: ProfileInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    values = payload.model_dump(exclude_none=True)
    values["updated_at"] = now_iso()
    if values.get("name"):
        await db.users.update_one({"id": user["id"]}, {"$set": {"name": values["name"]}})
    if "styles" in values and "preferred_styles" not in values:
        values["preferred_styles"] = values["styles"]
    elif "preferred_styles" in values and "styles" not in values:
        values["styles"] = values["preferred_styles"]

    await db.profiles.update_one({"user_id": user["id"]}, {"$set": {**values, "user_id": user["id"]}}, upsert=True)
    raw_profile = await get_profile(user["id"])
    full_profile = await get_full_profile(user["id"], db)
    return {
        "profile": raw_profile,
        "full_profile": full_profile,
        "fitness": fitness_calculations(profile_with_defaults(raw_profile)),
    }


@api_router.get("/profile/personalization")
async def get_personalization(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = await get_profile(user["id"]) or {}
    personalization_enabled = profile.get("personalization_enabled", True)
    hair_ctx = await build_personalization_context(user["id"], domain="hairstyle", db=db)
    skin_ctx = await build_personalization_context(user["id"], domain="skincare", db=db)
    fashion_ctx = await build_personalization_context(user["id"], domain="fashion", db=db)
    fitness_ctx = await build_personalization_context(user["id"], domain="fitness", db=db)

    return {
        "personalization_enabled": personalization_enabled,
        "preferences": {
            "likes": profile.get("likes", []),
            "dislikes": profile.get("dislikes", []),
            "preferred_budget": profile.get("preferred_budget", "mid_range"),
            "preferred_brands": profile.get("preferred_brands", []),
            "avoided_products_or_ingredients": profile.get("avoided_products_or_ingredients", []),
            "skincare_preferences": profile.get("skincare_preferences", {}),
            "preferred_styles": profile.get("preferred_styles") or profile.get("styles", []),
            "preferred_colors": profile.get("preferred_colors", []),
            "preferred_fit": profile.get("preferred_fit"),
            "preferred_occasions": profile.get("preferred_occasions", []),
            "fashion_budget": profile.get("fashion_budget"),
            "preferred_fashion_brands": profile.get("preferred_fashion_brands", []),
            "avoided_styles": profile.get("avoided_styles", []),
            "style_note": profile.get("style_note", ""),
            "appearance_preferences": profile.get("appearance_preferences", ""),
            "hairstyle_preference": profile.get("hairstyle_preference", ""),
            "fitness_preferences": profile.get("fitness_preferences", []),
        },
        "contexts": {
            "hairstyle": hair_ctx,
            "skincare": skin_ctx,
            "fashion": fashion_ctx,
            "fitness": fitness_ctx,
        },
    }


@api_router.put("/profile/personalization")
async def update_personalization(
    payload: PersonalizationInput, user: Dict[str, Any] = Depends(current_user)
) -> Dict[str, Any]:
    values = payload.model_dump(exclude_none=True)
    values["updated_at"] = now_iso()
    if "preferred_styles" in values and "styles" not in values:
        values["styles"] = values["preferred_styles"]

    await db.profiles.update_one({"user_id": user["id"]}, {"$set": {**values, "user_id": user["id"]}}, upsert=True)
    raw_profile = await get_profile(user["id"])
    return {
        "personalization_enabled": raw_profile.get("personalization_enabled", True),
        "profile": raw_profile,
    }


@api_router.delete("/profile/personalization")
async def reset_personalization(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    full_profile = await reset_personalization_data(user["id"], db)
    raw_profile = await get_profile(user["id"])
    return {
        "message": "Personalization preferences reset to neutral defaults",
        "profile": raw_profile,
        "full_profile": full_profile,
    }


@api_router.get("/fitness")
async def fitness(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = await get_profile(user["id"])
    return {"fitness": fitness_calculations(profile_with_defaults(profile)), "profile": profile}


@api_router.get("/fitness/nutrition-targets")
async def get_nutrition_targets(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = await get_profile(user["id"])
    return fitness_calculations(profile_with_defaults(profile))


@api_router.put("/fitness/nutrition-targets")
async def update_nutrition_targets(
    payload: NutritionTargetInput, user: Dict[str, Any] = Depends(current_user)
) -> Dict[str, Any]:
    values = payload.model_dump(exclude_none=True)
    values["updated_at"] = now_iso()
    await db.profiles.update_one(
        {"user_id": user["id"]},
        {"$set": {**values, "user_id": user["id"]}},
        upsert=True,
    )
    profile = await get_profile(user["id"])
    return fitness_calculations(profile_with_defaults(profile))


@api_router.post("/fitness/nutrition-targets/recalculate")
async def recalculate_nutrition_targets(
    user: Dict[str, Any] = Depends(current_user)
) -> Dict[str, Any]:
    profile = await get_profile(user["id"])
    fitness_data = fitness_calculations(profile_with_defaults(profile))
    return {
        "ai_recommended_targets": fitness_data["ai_recommended_targets"],
        "current_active_targets": fitness_data["active_targets"],
        "nutrition_target_mode": fitness_data["nutrition_target_mode"],
        "message": "AI recommendations computed successfully from your latest profile data.",
    }


@api_router.post("/weight-logs")
async def add_weight_log(payload: WeightLogInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    item = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "weight_kg": round(payload.weight_kg, 1),
        "logged_date": payload.logged_date or now_iso()[:10],
        "created_at": now_iso(),
    }
    await db.weight_logs.insert_one(item)
    await db.profiles.update_one({"user_id": user["id"]}, {"$set": {"weight_kg": item["weight_kg"], "updated_at": now_iso()}})
    return {key: item[key] for key in ("id", "weight_kg", "logged_date", "created_at")}


@api_router.get("/weight-logs")
async def weight_logs(user: Dict[str, Any] = Depends(current_user)) -> List[Dict[str, Any]]:
    cursor = db.weight_logs.find({"user_id": user["id"]}, {"_id": 0, "user_id": 0}).sort("logged_date", 1)
    return await cursor.to_list(100)


async def _process_face_skin_analysis(image_base64: Optional[str], user_id: str) -> Dict[str, Any]:
    raw_profile = await get_profile(user_id)
    profile = profile_with_defaults(raw_profile)
    user_prefs = (raw_profile or {}).get("skincare_preferences") or {
        "budget": "budget",
        "fragrance_preference": "fragrance_free",
        "routine_complexity": "balanced",
        "preferred_brands": ["Minimalist", "Cetaphil", "Dot & Key"],
        "avoided_ingredients": [],
    }

    pers_ctx = await build_personalization_context(user_id, domain="skincare", db=db)
    base_prompt = (
        "Analyze this portrait for cosmetic skin profile, face shape, and care guidance. "
        "Return strict JSON with skin_profile (skin_type, skin_tone, undertone, oiliness, dryness, visible_texture, redness, pores, blemish_prone_appearance, uneven_tone, confidence), "
        "visible_concerns, routine_level, analysis_notes, care_routine, face_shape, hair_texture, hair_thickness, hair_length, care."
    )
    prompt = format_gemini_context_prompt(pers_ctx, base_prompt)

    try:
        raw_ai_result = await run_gemini(prompt=prompt, image_base64=image_base64)
    except Exception as exc:
        logger.warning("Skin analysis AI call failed: %s", exc)
        raw_ai_result = None

    mode = "AI" if isinstance(raw_ai_result, dict) else "DEMO MODE"

    if isinstance(raw_ai_result, dict) and "skin_profile" in raw_ai_result:
        skin_data = sanitize_skin_analysis(raw_ai_result, profile)
    elif isinstance(raw_ai_result, dict):
        skin_type = raw_ai_result.get("skin_type") or "Combination"
        demo = demo_skin_analysis(profile)
        demo["skin_profile"]["skin_type"] = scrub_medical_terms(str(skin_type))
        if "visible_concerns" in raw_ai_result:
            demo["visible_concerns"] = [scrub_medical_terms(str(c)) for c in raw_ai_result["visible_concerns"]]
        skin_data = demo
    else:
        skin_data = demo_skin_analysis(profile)

    catalog_service = get_product_catalog_service()
    recommended_products = catalog_service.match_products(
        skin_profile=skin_data["skin_profile"],
        visible_concerns=skin_data["visible_concerns"],
        preferences=user_prefs,
    )

    # Legacy care array for backward compatibility
    legacy_care: List[Dict[str, str]] = []
    if isinstance(raw_ai_result, dict) and "care" in raw_ai_result and isinstance(raw_ai_result["care"], list):
        for item in raw_ai_result["care"][:3]:
            if isinstance(item, dict):
                legacy_care.append({"title": scrub_medical_terms(str(item.get("title") or "Care")), "detail": scrub_medical_terms(str(item.get("detail") or "Daily care"))})
            else:
                legacy_care.append({"title": scrub_medical_terms(str(item)), "detail": "Daily care"})
    else:
        for item in skin_data["care_routine"].get("am", [])[:3]:
            legacy_care.append({
                "title": str(item.get("title") or "Skincare Step"),
                "detail": str(item.get("detail") or "Daily care"),
            })

    face_shape = (raw_ai_result.get("face_shape") if isinstance(raw_ai_result, dict) else None) or profile.get("face_shape") or "Oblong"
    hair_texture = (raw_ai_result.get("hair_texture") if isinstance(raw_ai_result, dict) else None) or profile.get("hair_type") or "Straight"
    hair_thickness = (raw_ai_result.get("hair_thickness") if isinstance(raw_ai_result, dict) else None) or profile.get("hair_thickness") or "Thick"
    hair_length = (raw_ai_result.get("hair_length") if isinstance(raw_ai_result, dict) else None) or profile.get("hair_length") or "Long"

    status_val = skin_data.get("skin_analysis_status", "routine")
    review_recommended = bool(skin_data.get("professional_review_recommended", status_val == "professional_review"))

    record = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "mode": mode,
        "skin_profile": skin_data["skin_profile"],
        "visible_concerns": skin_data["visible_concerns"],
        "routine_level": skin_data["routine_level"],
        "skin_analysis_status": status_val,
        "professional_review_recommended": review_recommended,
        "analysis_notes": skin_data["analysis_notes"],
        "care_routine": skin_data["care_routine"],
        "recommended_products": recommended_products,
        "preferences": user_prefs,
        "disclaimer": DERMATOLOGY_DISCLAIMER,
        "affiliate_disclosure": AFFILIATE_DISCLOSURE,
        # Backward-compatible fields
        "face_shape": str(face_shape),
        "skin_type": skin_data["skin_profile"]["skin_type"],
        "hair_texture": str(hair_texture),
        "hair_thickness": str(hair_thickness),
        "hair_length": str(hair_length),
        "care": legacy_care,
        "created_at": now_iso(),
    }

    try:
        if hasattr(db, "appearance_analyses") and hasattr(db.appearance_analyses, "insert_one"):
            await db.appearance_analyses.insert_one(dict(record))
    except Exception as exc:
        logger.warning("appearance_analyses persistence failed: %s", exc)

    try:
        if hasattr(db, "skin_profiles") and hasattr(db.skin_profiles, "insert_one"):
            await db.skin_profiles.insert_one(dict(record))
    except Exception as exc:
        logger.warning("skin_profiles persistence failed: %s", exc)

    try:
        if hasattr(db, "profiles") and hasattr(db.profiles, "update_one"):
            await db.profiles.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "skin_type": skin_data["skin_profile"]["skin_type"],
                        "skin_tone": skin_data["skin_profile"]["skin_tone"],
                        "undertone": skin_data["skin_profile"]["undertone"],
                        "updated_at": now_iso(),
                    }
                },
            )
    except Exception as exc:
        logger.warning("profile update failed: %s", exc)

    return {key: record[key] for key in record if key not in {"user_id", "_id"}}


@api_router.post("/face/analyze")
async def analyze_face(payload: FaceAnalyzeInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    return await _process_face_skin_analysis(payload.image_base64, user["id"])


@api_router.post("/appearance/analyze")
async def analyze_appearance(payload: AppearanceInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    return await _process_face_skin_analysis(payload.image_base64, user["id"])


@api_router.get("/appearance/latest")
async def latest_appearance(user: Dict[str, Any] = Depends(current_user)) -> Optional[Dict[str, Any]]:
    record = await db.skin_profiles.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])
    if record:
        return record
    return await db.appearance_analyses.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])


@api_router.get("/skin-profile")
async def get_user_skin_profile(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    latest = await db.skin_profiles.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])
    raw_profile = await get_profile(user["id"])
    profile = profile_with_defaults(raw_profile)
    user_prefs = raw_profile.get("skincare_preferences") or {
        "budget": "budget",
        "fragrance_preference": "fragrance_free",
        "routine_complexity": "balanced",
        "preferred_brands": ["Minimalist", "Cetaphil", "Dot & Key"],
        "avoided_ingredients": [],
    }

    if not latest:
        demo = demo_skin_analysis(profile)
        catalog_service = get_product_catalog_service()
        recs = catalog_service.match_products(
            skin_profile=demo["skin_profile"],
            visible_concerns=demo["visible_concerns"],
            preferences=user_prefs,
        )
        return {
            "mode": "DEMO MODE",
            "skin_profile": demo["skin_profile"],
            "visible_concerns": demo["visible_concerns"],
            "routine_level": demo["routine_level"],
            "skin_analysis_status": demo.get("skin_analysis_status", "routine"),
            "professional_review_recommended": demo.get("professional_review_recommended", False),
            "analysis_notes": demo["analysis_notes"],
            "care_routine": demo["care_routine"],
            "recommended_products": recs,
            "preferences": user_prefs,
            "disclaimer": DERMATOLOGY_DISCLAIMER,
            "affiliate_disclosure": AFFILIATE_DISCLOSURE,
        }

    return latest


@api_router.put("/skin-profile/preferences")
async def update_skin_preferences(payload: SkincarePreferencesInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    prefs_dict = payload.model_dump(exclude_none=True)
    await db.profiles.update_one(
        {"user_id": user["id"]},
        {"$set": {"skincare_preferences": prefs_dict, "updated_at": now_iso()}},
        upsert=True,
    )

    latest = await db.skin_profiles.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])
    catalog_service = get_product_catalog_service()
    if latest and "skin_profile" in latest:
        skin_profile = latest["skin_profile"]
        concerns = latest.get("visible_concerns", [])
    else:
        demo = demo_skin_analysis()
        skin_profile = demo["skin_profile"]
        concerns = demo["visible_concerns"]

    matched_products = catalog_service.match_products(skin_profile, concerns, prefs_dict)

    if latest:
        await db.skin_profiles.update_one(
            {"id": latest.get("id"), "user_id": user["id"]},
            {"$set": {"recommended_products": matched_products, "preferences": prefs_dict, "updated_at": now_iso()}},
        )

    return {
        "preferences": prefs_dict,
        "recommended_products": matched_products,
        "affiliate_disclosure": AFFILIATE_DISCLOSURE,
    }


@api_router.get("/products/recommendations")
async def get_product_recommendations(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    raw_profile = await get_profile(user["id"])
    user_prefs = raw_profile.get("skincare_preferences") or {}
    latest = await db.skin_profiles.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])
    catalog_service = get_product_catalog_service()

    if latest and "skin_profile" in latest:
        skin_profile = latest["skin_profile"]
        concerns = latest.get("visible_concerns", [])
    else:
        demo = demo_skin_analysis()
        skin_profile = demo["skin_profile"]
        concerns = demo["visible_concerns"]

    recs = catalog_service.match_products(skin_profile, concerns, user_prefs)
    return {
        "recommendations": recs,
        "count": len(recs),
        "affiliate_disclosure": AFFILIATE_DISCLOSURE,
    }


@api_router.get("/products/{product_id}")
async def get_product_details(product_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    catalog_service = get_product_catalog_service()
    product = catalog_service.get_product_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail=f"Product with ID '{product_id}' not found")
    return product


@api_router.get("/dermatologists/nearby")
async def get_nearby_dermatologists(
    lat: Optional[float] = Query(None, ge=-90, le=90),
    lng: Optional[float] = Query(None, ge=-180, le=180),
    query: Optional[str] = Query(None, max_length=100),
    radius_km: float = Query(25.0, ge=1.0, le=100.0),
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    service = get_dermatologist_service()
    return await service.search_nearby(lat=lat, lng=lng, query=query, radius_km=radius_km)



@api_router.post("/hairstyle")
async def hairstyle(payload: HairstyleInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = profile_with_defaults(await get_profile(user["id"]))
    pers_ctx = await build_personalization_context(user["id"], domain="hairstyle", current_request={"preference": payload.preference}, db=db)
    base_prompt = (
        f"Profile: {json.dumps(profile)}. AI suggests Long layered flow. User preference: {payload.preference}. "
        "Return JSON with keys suggestion, preference, result, explanation. Current user preference MUST override saved preferences."
    )
    prompt = format_gemini_context_prompt(pers_ctx, base_prompt)
    try:
        ai_result = await run_gemini(prompt)
    except Exception as exc:  # noqa: BLE001
        logger.warning("hairstyle AI call failed: %s", exc)
        ai_result = None
    mode = "AI" if isinstance(ai_result, dict) else "DEMO MODE"
    preference_lower = payload.preference.lower()
    default_final = "Customized Long Wolf Cut" if "wolf" in preference_lower else f"Personalized {payload.preference[:36]}"
    fallback = {
        "suggestion": "Long layered flow",
        "preference": payload.preference,
        "result": default_final,
        "explanation": "Your preference leads the cut while keeping the length and movement VYBE suggested.",
    }
    data = ai_result if isinstance(ai_result, dict) else fallback
    result = {
        "suggestion": str(data.get("suggestion") or fallback["suggestion"]),
        "preference": str(data.get("preference") or payload.preference),
        "result": str(data.get("result") or fallback["result"]),
        "explanation": str(data.get("explanation") or fallback["explanation"]),
    }
    try:
        await db.profiles.update_one(
            {"user_id": user["id"]},
            {"$set": {"hairstyle_preference": payload.preference, "hairstyle_result": result["result"], "updated_at": now_iso()}},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("hairstyle persistence failed: %s", exc)
    return {"mode": mode, **result}


@api_router.post("/hairstyle/generate-look")
async def generate_hairstyle_look(payload: HairstyleLookInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = profile_with_defaults(await get_profile(user["id"]))
    user_image_b64 = payload.user_image_base64

    # If user didn't attach an image in the request, try fetching their latest appearance scan
    if not user_image_b64:
        recent_scan = await db.appearance_analyses.find_one({"user_id": user["id"]}, sort=[("created_at", -1)])
        if recent_scan and recent_scan.get("image_base64"):
            user_image_b64 = recent_scan.get("image_base64")

    # 1. Visual generation (Gemini image model or fallback canvas)
    img_bytes, mime, source = await run_gemini_look_generation(
        user_image_base64=user_image_b64,
        preference=payload.preference,
        reference_image_base64=payload.reference_image_base64,
        profile=profile,
    )

    # 2. Text recommendation and advice
    pers_ctx = await build_personalization_context(user["id"], domain="hairstyle", current_request={"preference": payload.preference}, db=db)
    base_advice_prompt = (
        f"Profile: {json.dumps(profile)}. Hairstyle preference: '{payload.preference}'. "
        "Generate a structured hairstyle recommendation. Return JSON with keys: style_title, suggestion, explanation, "
        "breakdown (array of 3 strings), styling_tips (array of 3 strings), recommended_products (array of 3 strings), why_it_works (string). "
        "Current user preference MUST control the style."
    )
    ai_prompt = format_gemini_context_prompt(pers_ctx, base_advice_prompt)
    try:
        ai_data = await run_gemini(ai_prompt)
    except Exception as exc:  # noqa: BLE001
        logger.warning("hairstyle look advice AI call failed: %s", exc)
        ai_data = None

    preference_lower = payload.preference.lower()
    default_title = "Customized Long Wolf Cut" if "wolf" in preference_lower else f"Personalized {payload.preference[:32]}"
    fallback_advice = {
        "style_title": default_title,
        "suggestion": "Long layered flow",
        "explanation": "Your preference leads the cut while keeping natural face framing, movement and proportion.",
        "breakdown": [
            "Face framing layers starting around the cheekbones",
            "Textured crown layers for natural volume and lift",
            "Soft tapered perimeter for effortless movement",
        ],
        "styling_tips": [
            "Apply sea salt texturizing spray to damp hair",
            "Blow dry with hands or round brush lifting at roots",
            "Finish with a matte styling cream or paste for definition",
        ],
        "recommended_products": [
            "Lightweight Texturizing Sea Salt Spray",
            "Matte Styling Clay / Cream",
            "Nourishing Argan Hair Oil",
        ],
        "why_it_works": "Balances your facial proportions and adds natural volume while keeping daily maintenance low.",
    }

    data = ai_data if isinstance(ai_data, dict) else fallback_advice
    style_title = str(data.get("style_title") or fallback_advice["style_title"])
    suggestion = str(data.get("suggestion") or fallback_advice["suggestion"])
    explanation = str(data.get("explanation") or fallback_advice["explanation"])
    breakdown = [str(x) for x in (data.get("breakdown") or fallback_advice["breakdown"]) if x]
    styling_tips = [str(x) for x in (data.get("styling_tips") or fallback_advice["styling_tips"]) if x]
    recommended_products = [str(x) for x in (data.get("recommended_products") or fallback_advice["recommended_products"]) if x]
    why_it_works = str(data.get("why_it_works") or fallback_advice["why_it_works"])

    import base64
    look_id = str(uuid.uuid4())
    token = hairstyle_media_token(user["id"], look_id)
    data_uri = f"data:{mime};base64,{base64.b64encode(img_bytes).decode('ascii')}"

    doc = {
        "id": look_id,
        "user_id": user["id"],
        "status": "completed",
        "source": source,
        "mode": "AI" if source == "gemini" else "DEMO MODE",
        "preference": payload.preference,
        "style_title": style_title,
        "suggestion": suggestion,
        "result": style_title,
        "explanation": explanation,
        "breakdown": breakdown,
        "styling_tips": styling_tips,
        "recommended_products": recommended_products,
        "why_it_works": why_it_works,
        "image_mime": mime,
        "image_bytes": img_bytes,
        "saved": False,
        "created_at": now_iso(),
    }

    try:
        await db.hairstyle_looks.insert_one(dict(doc))
        await db.profiles.update_one(
            {"user_id": user["id"]},
            {"$set": {"hairstyle_preference": payload.preference, "hairstyle_result": style_title, "updated_at": now_iso()}},
        )
        logger.info("Hairstyle look generated: look_id=%s, source=%s, mode=%s, style_title='%s'", look_id, source, doc["mode"], style_title)
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to persist hairstyle look: %s", exc)


    return {
        "id": look_id,
        "status": "completed",
        "source": source,
        "mode": "AI" if source == "gemini" else "DEMO MODE",
        "image_url": f"/api/hairstyle/looks/{look_id}/image?t={token}",
        "image_base64": data_uri,
        "preference": payload.preference,
        "style_title": style_title,
        "suggestion": suggestion,
        "result": style_title,
        "explanation": explanation,
        "breakdown": breakdown,
        "styling_tips": styling_tips,
        "recommended_products": recommended_products,
        "why_it_works": why_it_works,
        "saved": False,
        "created_at": doc["created_at"],
    }


@api_router.get("/hairstyle/looks/{look_id}/image")
async def get_hairstyle_look_image(
    look_id: str,
    t: Optional[str] = Query(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Response:
    user_id = None
    if t:
        try:
            payload = jwt.decode(t, JWT_SECRET, algorithms=["HS256"])
            if payload.get("kind") == "hairstyle-look" and payload.get("look") == look_id:
                user_id = payload.get("sub")
        except Exception:
            pass
    if not user_id and credentials:
        try:
            payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
            user_id = payload.get("sub")
        except Exception:
            pass

    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid media token or unauthorized session")

    look = await db.hairstyle_looks.find_one({"id": look_id, "user_id": user_id})
    if not look or not look.get("image_bytes"):
        raise HTTPException(status_code=404, detail="Hairstyle look image not found")

    return Response(content=look["image_bytes"], media_type=look.get("image_mime", "image/jpeg"))


@api_router.post("/hairstyle/looks/{look_id}/save")
async def save_hairstyle_look(look_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    res = await db.hairstyle_looks.update_one({"id": look_id, "user_id": user["id"]}, {"$set": {"saved": True}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Hairstyle look not found")
    return {"id": look_id, "saved": True}


@api_router.get("/hairstyle/looks")
async def list_hairstyle_looks(user: Dict[str, Any] = Depends(current_user)) -> List[Dict[str, Any]]:
    cursor = db.hairstyle_looks.find({"user_id": user["id"]}, {"_id": 0, "image_bytes": 0}).sort("created_at", -1)
    items = await cursor.to_list(50)
    for it in items:
        it["image_url"] = f"/api/hairstyle/looks/{it['id']}/image?t={hairstyle_media_token(user['id'], it['id'])}"
    return items



def fashion_demo(payload: FashionInput, profile: Dict[str, Any]) -> Dict[str, Any]:
    joined = " ".join(payload.styles + [payload.style_note, " ".join(profile.get("styles", []))]).lower()
    oversized = "oversized" in joined or "streetwear" in joined
    style = "Oversized Streetwear" if oversized else (payload.styles[0] if payload.styles else "Personal Minimal")
    return {
        "style_match": style,
        "occasion": payload.occasion,
        "top": "Oversized black T-shirt" if oversized else "Relaxed textured overshirt",
        "bottom": "Relaxed cargo pants" if oversized else "Straight-leg tailored trousers",
        "shoes": "Minimal sneakers",
        "accessories": "Silver accessories",
        "colors": "Black, charcoal and cool white",
        "fit": "Relaxed, not extremely baggy",
        "signals": {"fit": "Strong", "color": "Strong", "proportion": "Balanced", "style_match": "High"},
        "explanation": "The proportions keep your preferred oversized attitude controlled and easy to wear.",
    }


def fashion_text(value: Any) -> str:
    if isinstance(value, dict):
        ordered = [value[key] for key in ("item", "details", "overall_fit") if value.get(key)]
        parts = ordered or list(value.values())
        return " · ".join(fashion_text(item) for item in parts) or "Personalized recommendation"
    if isinstance(value, list):
        return " · ".join(str(item) for item in value)
    return str(value or "Personalized recommendation")


def normalize_fashion(data: Any, payload: FashionInput, profile: Dict[str, Any]) -> Dict[str, Any]:
    fallback = fashion_demo(payload, profile)
    if not isinstance(data, dict):
        data = {}
    normalized = {**fallback, **data}
    for key in ("style_match", "occasion", "top", "bottom", "shoes", "accessories", "colors", "fit", "explanation"):
        normalized[key] = fashion_text(normalized.get(key))
    signals = normalized.get("signals")
    if not isinstance(signals, dict):
        signals = fallback["signals"]
    normalized["signals"] = {key: fashion_text(signals.get(key, fallback["signals"][key])) for key in fallback["signals"]}
    return normalized


@api_router.post("/fashion/recommend")
async def fashion(payload: FashionInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = profile_with_defaults(await get_profile(user["id"]))
    pers_ctx = await build_personalization_context(
        user["id"],
        domain="fashion",
        current_request={"styles": payload.styles, "style_note": payload.style_note, "occasion": payload.occasion},
        db=db,
    )
    base_prompt = (
        f"Selected styles: {payload.styles}. Custom preference: '{payload.style_note}'. "
        f"Occasion: '{payload.occasion}'. Return JSON with style_match, occasion, top, bottom, shoes, accessories, "
        "colors, fit, signals (fit/color/proportion/style_match), explanation. Current user preference overrides generic suggestions."
    )
    prompt = format_gemini_context_prompt(pers_ctx, base_prompt)
    try:
        ai_result = await run_ai(prompt)
    except Exception as exc:  # noqa: BLE001
        logger.warning("fashion AI call failed: %s", exc)
        ai_result = None
    mode = "AI" if isinstance(ai_result, dict) else "DEMO MODE"
    try:
        normalized = normalize_fashion(ai_result, payload, profile)
    except Exception as exc:  # noqa: BLE001
        logger.warning("fashion normalization failed: %s", exc)
        mode = "DEMO MODE"
        normalized = normalize_fashion({}, payload, profile)
    record = {"id": str(uuid.uuid4()), "user_id": user["id"], "mode": mode, **normalized, "created_at": now_iso()}
    try:
        await db.fashion_recommendations.insert_one(dict(record))
        update_doc: Dict[str, Any] = {"style_note": payload.style_note, "updated_at": now_iso()}
        existing_prof = await get_profile(user["id"])
        if not existing_prof or not existing_prof.get("preferred_styles"):
            update_doc["styles"] = payload.styles
        await db.profiles.update_one(
            {"user_id": user["id"]},
            {"$set": update_doc},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("fashion persistence failed: %s", exc)
    return {key: value for key, value in record.items() if key not in {"user_id", "_id"}}


def tryon_media_token(user_id: str, job_id: str) -> str:
    payload = {"sub": user_id, "job": job_id, "kind": "tryon-media", "exp": datetime.now(timezone.utc) + timedelta(hours=6)}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


@api_router.get("/home/summary")
async def home_summary(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    user_id = user["id"]
    profile = await get_profile(user_id)

    # Check if user has explicit fitness profile data
    has_fitness_profile = bool(profile and (profile.get("weight_kg") is not None or profile.get("goal") is not None))
    fitness_data = fitness_calculations(profile_with_defaults(profile)) if (profile and profile.get("weight_kg")) else None

    # Weight logs
    weight_cursor = db.weight_logs.find({"user_id": user_id}, {"_id": 0, "user_id": 0}).sort("logged_date", 1)
    weight_logs_list = await weight_cursor.to_list(100)

    # Latest appearance / skin profile
    skin_record = await db.skin_profiles.find_one({"user_id": user_id}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])
    if not skin_record:
        skin_record = await db.appearance_analyses.find_one({"user_id": user_id}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])

    # Latest fashion recommendation
    fashion_record = await db.fashion_recommendations.find_one({"user_id": user_id}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])

    # Hairstyle looks (latest & saved)
    hair_cursor = db.hairstyle_looks.find({"user_id": user_id}, {"_id": 0, "image_bytes": 0}).sort("created_at", -1)
    all_hair_looks = await hair_cursor.to_list(20)
    for it in all_hair_looks:
        it["image_url"] = f"/api/hairstyle/looks/{it['id']}/image?t={hairstyle_media_token(user_id, it['id'])}"

    latest_hair_look = all_hair_looks[0] if all_hair_looks else None
    saved_hair_looks = [it for it in all_hair_looks if it.get("saved")]

    # Saved try-on looks
    tryon_cursor = db.tryon_jobs.find({"user_id": user_id, "saved": True, "status": "completed"}, {"_id": 0}).sort("created_at", -1).limit(10)
    saved_tryon_looks = []
    async for job in tryon_cursor:
        t = tryon_media_token(user_id, job["id"])
        saved_tryon_looks.append({
            "id": job["id"],
            "status": job["status"],
            "mode": job["mode"],
            "provider": job["provider"],
            "model": job["model"],
            "garment_slot": job.get("garment_slot", "top"),
            "preference": job.get("preference", ""),
            "prompt": job.get("prompt", ""),
            "error": job.get("error"),
            "fallback_reason": job.get("fallback_reason"),
            "progress": job.get("progress"),
            "saved": bool(job.get("saved")),
            "created_at": job["created_at"],
            "updated_at": job.get("updated_at"),
            "garment_url": f"/api/tryon/{job['id']}/garment?t={t}",
            "video_url": f"/api/tryon/{job['id']}/video?t={t}" if job.get("result_file_id") else None,
        })

    return {
        "user": user_public(user),
        "profile": profile,
        "fitness": fitness_data,
        "has_fitness_profile": has_fitness_profile,
        "weight_logs": weight_logs_list,
        "latest_appearance": skin_record,
        "latest_fashion": fashion_record,
        "latest_hairstyle_look": latest_hair_look,
        "saved_hairstyle_looks": saved_hair_looks,
        "saved_tryon_looks": saved_tryon_looks,
    }


@api_router.get("/fashion/latest")
async def latest_fashion(user: Dict[str, Any] = Depends(current_user)) -> Optional[Dict[str, Any]]:
    return await db.fashion_recommendations.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])


app.include_router(api_router)
app.include_router(create_tryon_router(db, current_user, get_profile, JWT_SECRET), prefix="/api")
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client() -> None:
    client.close()