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
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, EmailStr, Field
from starlette.middleware.cors import CORSMiddleware

from tryon_routes import create_tryon_router

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get("DB_NAME", "test_database")]

JWT_SECRET = os.getenv("JWT_SECRET", "vybe-local-secret-change-in-production")
LLM_KEY = os.getenv("EMERGENT_LLM_KEY", "").strip()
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
    "hair_length": "Long",
    "hair_type": "Straight",
    "hair_thickness": "Thick",
    "styles": ["Oversized", "Streetwear"],
    "style_note": "I like oversized clothes but I don't want extremely baggy outfits.",
    "appearance_preferences": "Keep my hair long with a clean, textured shape.",
}


class RegisterInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=2, max_length=60)


class LoginInput(BaseModel):
    email: EmailStr
    password: str


class ProfileInput(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=13, le=100)
    gender: Optional[str] = None
    height_cm: Optional[float] = Field(default=None, ge=100, le=250)
    weight_kg: Optional[float] = Field(default=None, ge=30, le=300)
    activity_level: Optional[str] = None
    goal: Optional[str] = None
    hair_length: Optional[str] = None
    hair_type: Optional[str] = None
    hair_thickness: Optional[str] = None
    styles: Optional[List[str]] = None
    style_note: Optional[str] = None
    appearance_preferences: Optional[str] = None


class WeightLogInput(BaseModel):
    weight_kg: float = Field(gt=20, lt=400)
    logged_date: Optional[str] = None


class AppearanceInput(BaseModel):
    image_base64: Optional[str] = None


class HairstyleInput(BaseModel):
    preference: str = Field(min_length=2, max_length=500)


class FashionInput(BaseModel):
    styles: List[str] = Field(default_factory=list)
    style_note: str = ""
    occasion: str = "College"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def user_public(user: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": user["id"], "email": user["email"], "name": user.get("name", "")}


def create_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)}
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
    calories = max(1200 if gender == "female" else 1500, maintenance + goal_adjustment)
    protein = max(80, weight * (2.0 if goal == "Fat Loss" else 1.7))
    fat = max(40, weight * 0.8)
    carbs = max(80, (calories - (protein * 4) - (fat * 9)) / 4)
    return {
        "bmi": round(weight / ((height / 100) ** 2), 1),
        "bmr": round(bmr),
        "maintenance_calories": round(maintenance),
        "calories": round(calories),
        "protein_g": round(protein),
        "carbs_g": round(carbs),
        "fat_g": round(fat),
        "water_l": round(max(2.2, weight * 0.035), 1),
        "goal": goal,
        "activity_level": activity,
        "estimated": True,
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
    """Replaceable AI boundary. Any provider failure intentionally returns None."""
    if not LLM_KEY:
        return None
    try:
        from emergentintegrations.llm.chat import ImageContent, LlmChat, StreamDone, TextDelta, UserMessage

        chat = LlmChat(
            api_key=LLM_KEY,
            session_id=str(uuid.uuid4()),
            system_message=(
                "You are VYBE, a safe personal transformation assistant. Return strict JSON only. "
                "Never diagnose medical conditions, prescribe medication, or make absolute appearance claims. "
                "Use observation language and recommend a qualified dermatologist for significant or unclear concerns."
            ),
        ).with_model("openai", "gpt-5.4")
        contents = None
        if image_base64:
            clean_image = image_base64.split(",", 1)[-1]
            contents = [ImageContent(image_base64=clean_image)]
        message = UserMessage(text=prompt, file_contents=contents or [])

        async def collect() -> str:
            chunks: List[str] = []
            async for event in chat.stream_message(message):
                if isinstance(event, TextDelta):
                    chunks.append(event.content)
                elif isinstance(event, StreamDone):
                    break
            return "".join(chunks)

        return extract_json(await asyncio.wait_for(collect(), timeout=28))
    except Exception as exc:  # AI is an enhancement; core app must keep working.
        logger.warning("AI unavailable, using demo mode: %s", exc)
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


@api_router.put("/profile")
async def update_profile(payload: ProfileInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    values = payload.model_dump(exclude_none=True)
    values["updated_at"] = now_iso()
    if values.get("name"):
        await db.users.update_one({"id": user["id"]}, {"$set": {"name": values["name"]}})
    await db.profiles.update_one({"user_id": user["id"]}, {"$set": {**values, "user_id": user["id"]}}, upsert=True)
    return {"profile": await get_profile(user["id"]), "fitness": fitness_calculations(profile_with_defaults(await get_profile(user["id"]))) }


@api_router.get("/fitness")
async def fitness(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = await get_profile(user["id"])
    return {"fitness": fitness_calculations(profile_with_defaults(profile)), "profile": profile}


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


@api_router.post("/appearance/analyze")
async def analyze_appearance(payload: AppearanceInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = profile_with_defaults(await get_profile(user["id"]))
    prompt = (
        "Analyze this portrait for safe appearance guidance. Return JSON with keys face_shape, skin_type, "
        "hair_texture, hair_thickness, hair_length, visible_concerns (array), care (array of title/detail). "
        "Only describe visible appearance observations; do not diagnose."
    )
    try:
        result = await run_ai(prompt, payload.image_base64)
    except Exception as exc:  # noqa: BLE001
        logger.warning("appearance AI call failed: %s", exc)
        result = None
    mode = "AI" if isinstance(result, dict) else "DEMO MODE"
    try:
        analysis = sanitize_appearance(result, profile)
    except Exception as exc:  # noqa: BLE001
        logger.warning("appearance sanitization failed: %s", exc)
        mode = "DEMO MODE"
        analysis = sanitize_appearance({}, profile)
    record = {"id": str(uuid.uuid4()), "user_id": user["id"], "mode": mode, **analysis, "created_at": now_iso()}
    try:
        await db.appearance_analyses.insert_one(dict(record))
    except Exception as exc:  # noqa: BLE001
        logger.warning("appearance persistence failed: %s", exc)
    return {key: record[key] for key in record if key not in {"user_id", "_id"}}


@api_router.get("/appearance/latest")
async def latest_appearance(user: Dict[str, Any] = Depends(current_user)) -> Optional[Dict[str, Any]]:
    return await db.appearance_analyses.find_one({"user_id": user["id"]}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)])


@api_router.post("/hairstyle")
async def hairstyle(payload: HairstyleInput, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    profile = profile_with_defaults(await get_profile(user["id"]))
    prompt = (
        f"Profile: {json.dumps(profile)}. AI suggests Long layered flow. User preference: {payload.preference}. "
        "Return JSON with keys suggestion, preference, result, explanation. User preference must control result."
    )
    try:
        ai_result = await run_ai(prompt)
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
    prompt = (
        f"User profile: {json.dumps(profile)}. Selected styles: {payload.styles}. Custom preference: {payload.style_note}. "
        f"Occasion: {payload.occasion}. Return JSON with style_match, occasion, top, bottom, shoes, accessories, "
        "colors, fit, signals (fit/color/proportion/style_match), explanation. User preference overrides generic suggestions."
    )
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
        await db.profiles.update_one(
            {"user_id": user["id"]},
            {"$set": {"styles": payload.styles, "style_note": payload.style_note, "updated_at": now_iso()}},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("fashion persistence failed: %s", exc)
    return {key: value for key, value in record.items() if key not in {"user_id", "_id"}}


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