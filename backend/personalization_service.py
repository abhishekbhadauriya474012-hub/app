"""Centralized Personalization Engine & Profile Context Service for VYBE.

Handles:
- Profile normalization and aggregation across Fitness, Appearance, Hair, Fashion, and Saved content.
- Selective domain-based context extraction for Gemini AI prompts.
- Personalization ON/OFF toggle enforcement.
- Strict priority hierarchy:
    Current Explicit User Request > Current Explicit Preference > Saved VYBE Profile Preference > General AI Recommendation.
- Privacy & Safety: strips credentials, secrets, tokens, passwords, and precise GPS coordinates.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger("vybe.personalization")

VALID_DOMAINS = {"hairstyle", "skincare", "fashion", "fitness"}

DEFAULT_PREFERENCES: Dict[str, Any] = {
    "personalization_enabled": True,
    "likes": [],
    "dislikes": [],
    "preferred_budget": "mid_range",
    "preferred_brands": [],
    "avoided_products_or_ingredients": [],
    "preferred_styles": [],
    "preferred_colors": [],
    "preferred_fit": "Relaxed",
    "preferred_occasions": [],
    "fashion_budget": "mid_range",
    "preferred_fashion_brands": [],
    "avoided_styles": [],
    "style_note": "",
    "appearance_preferences": "",
    "hairstyle_preference": "",
    "fitness_preferences": [],
    "skincare_preferences": {
        "budget": "any",
        "fragrance_preference": "no_preference",
        "routine_complexity": "balanced",
        "preferred_brands": [],
        "avoided_ingredients": [],
        "specific_concerns": [],
    },
}


def sanitize_private_fields(data: Any) -> Any:
    """Recursively removes sensitive attributes such as passwords, tokens, API keys, and GPS coords."""
    sensitive_substrings = [
        "password",
        "secret",
        "token",
        "api_key",
        "apikey",
        "auth",
        "gps",
        "latitude",
        "longitude",
        "coords",
        "coordinate",
    ]
    exact_sensitive = {"lat", "lng", "jwt", "hash", "salt"}

    if isinstance(data, dict):
        cleaned = {}
        for key, value in data.items():
            k_lower = str(key).lower()
            if k_lower in exact_sensitive or any(sub in k_lower for sub in sensitive_substrings):
                continue
            cleaned[key] = sanitize_private_fields(value)
        return cleaned
    if isinstance(data, list):
        return [sanitize_private_fields(item) for item in data]
    return data


def _parse_user_and_db(args: tuple, kwargs: Dict[str, Any]) -> tuple[str, Any]:
    """Helper to flexibly extract user_id and db regardless of argument order or keywords."""
    user_id: Optional[str] = kwargs.get("user_id")
    db: Any = kwargs.get("db")

    for arg in args:
        if isinstance(arg, str):
            if not user_id:
                user_id = arg
        else:
            if db is None:
                db = arg

    if not user_id:
        user_id = "demo-user-id"
    if db is None:
        from server import db as default_db
        db = default_db

    return user_id, db


async def _safe_find_one(collection: Any, query: Dict[str, Any], projection: Optional[Dict[str, Any]] = None, **kwargs: Any) -> Optional[Dict[str, Any]]:
    if not hasattr(collection, "find_one"):
        return None
    try:
        res = collection.find_one(query, projection, **kwargs) if projection is not None else collection.find_one(query, **kwargs)
        if asyncio.iscoroutine(res) or hasattr(res, "__await__"):
            res = await res
        return res if isinstance(res, dict) else None
    except Exception as exc:
        logger.debug("safe_find_one exception: %s", exc)
        return None


async def _safe_to_list(collection: Any, query: Dict[str, Any], projection: Optional[Dict[str, Any]] = None, length: int = 50, sort: Optional[List[tuple]] = None) -> List[Dict[str, Any]]:
    if not hasattr(collection, "find"):
        return []
    try:
        cursor = collection.find(query, projection) if projection is not None else collection.find(query)
        if sort and hasattr(cursor, "sort"):
            cursor = cursor.sort(sort) if isinstance(sort, list) else cursor.sort(*sort)
        if hasattr(cursor, "to_list"):
            res = cursor.to_list(length)
            if asyncio.iscoroutine(res) or hasattr(res, "__await__"):
                res = await res
            return res if isinstance(res, list) else []
        return []
    except Exception as exc:
        logger.debug("safe_to_list exception: %s", exc)
        return []


async def get_full_profile(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Retrieves and aggregates complete profile, fitness calculations, skin profile,
    fashion preferences, and referenced saved content without data duplication.
    """
    user_id, db = _parse_user_and_db(args, kwargs)

    profile = await _safe_find_one(getattr(db, "profiles", None), {"user_id": user_id}, {"_id": 0}) or {}
    user = await _safe_find_one(getattr(db, "users", None), {"id": user_id}, {"_id": 0, "password_hash": 0}) or {}

    # 1. Latest skin profile / appearance analysis
    skin_record = await _safe_find_one(
        getattr(db, "skin_profiles", None), {"user_id": user_id}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)]
    )
    if not skin_record:
        skin_record = await _safe_find_one(
            getattr(db, "appearance_analyses", None), {"user_id": user_id}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)]
        )

    # 2. Latest fashion recommendation
    fashion_record = await _safe_find_one(
        getattr(db, "fashion_recommendations", None), {"user_id": user_id}, {"_id": 0, "user_id": 0}, sort=[("created_at", -1)]
    )

    # 3. Referenced Saved Content (aggregated without media duplication)
    saved_hairstyles = await _safe_to_list(
        getattr(db, "hairstyle_looks", None), {"user_id": user_id, "saved": True}, {"_id": 0, "user_id": 0}, length=50, sort=[("created_at", -1)]
    )
    saved_tryons = await _safe_to_list(
        getattr(db, "tryon_jobs", None), {"user_id": user_id, "saved": True}, {"_id": 0, "user_id": 0}, length=50, sort=[("created_at", -1)]
    )
    saved_outfits = await _safe_to_list(
        getattr(db, "fashion_recommendations", None), {"user_id": user_id, "saved": True}, {"_id": 0, "user_id": 0}, length=50, sort=[("created_at", -1)]
    )
    saved_skincare_routines = await _safe_to_list(
        getattr(db, "skin_profiles", None), {"user_id": user_id, "saved": True}, {"_id": 0, "user_id": 0}, length=50, sort=[("created_at", -1)]
    )

    return {
        "user_id": user_id,
        "name": profile.get("name") or user.get("name", ""),
        "email": user.get("email", ""),
        "basic": {
            "name": profile.get("name") or user.get("name", ""),
            "age": profile.get("age"),
            "gender": profile.get("gender"),
            "height_cm": profile.get("height_cm"),
            "weight_kg": profile.get("weight_kg"),
        },
        "fitness": {
            "fitness_goal": profile.get("goal"),
            "activity_level": profile.get("activity_level"),
            "nutrition_target_mode": profile.get("nutrition_target_mode") or "ai_recommended",
            "custom_calorie_target": profile.get("custom_calorie_target"),
            "custom_protein_g": profile.get("custom_protein_g"),
            "custom_carbs_g": profile.get("custom_carbs_g"),
            "custom_fat_g": profile.get("custom_fat_g"),
            "calorie_target": profile.get("custom_calorie_target") if profile.get("nutrition_target_mode") == "custom" else profile.get("calorie_target"),
            "macro_targets": profile.get("macro_targets"),
            "fitness_preferences": profile.get("fitness_preferences", []),
        },
        "appearance": {
            "skin_type": profile.get("skin_type") or (skin_record.get("skin_profile", {}).get("skin_type") if skin_record and isinstance(skin_record.get("skin_profile"), dict) else (skin_record.get("skin_type") if skin_record else None)),
            "skin_tone": profile.get("skin_tone") or (skin_record.get("skin_profile", {}).get("skin_tone") if skin_record and isinstance(skin_record.get("skin_profile"), dict) else (skin_record.get("skin_tone") if skin_record else None)),
            "undertone": profile.get("undertone") or (skin_record.get("skin_profile", {}).get("undertone") if skin_record and isinstance(skin_record.get("skin_profile"), dict) else (skin_record.get("undertone") if skin_record else None)),
            "hair_texture": profile.get("hair_texture") or profile.get("hair_type"),
            "hair_length": profile.get("hair_length"),
            "hair_thickness": profile.get("hair_thickness"),
            "hairstyle_preference": profile.get("hairstyle_preference"),
            "hairstyle_result": profile.get("hairstyle_result"),
            "appearance_preferences": profile.get("appearance_preferences"),
            "latest_skin_analysis": skin_record,
        },
        "fashion": {
            "preferred_styles": profile.get("preferred_styles") or profile.get("styles", []),
            "preferred_colors": profile.get("preferred_colors", []),
            "preferred_fit": profile.get("preferred_fit"),
            "preferred_occasions": profile.get("preferred_occasions", []),
            "fashion_budget": profile.get("fashion_budget"),
            "preferred_brands": profile.get("preferred_fashion_brands") or profile.get("preferred_brands", []),
            "avoided_styles": profile.get("avoided_styles", []),
            "style_note": profile.get("style_note", ""),
            "latest_recommendation": fashion_record,
        },
        "preferences": {
            "personalization_enabled": profile.get("personalization_enabled", True),
            "likes": profile.get("likes", []),
            "dislikes": profile.get("dislikes", []),
            "preferred_budget": profile.get("preferred_budget", "mid_range"),
            "preferred_brands": profile.get("preferred_brands", []),
            "avoided_products_or_ingredients": profile.get("avoided_products_or_ingredients", []),
            "skincare_preferences": profile.get("skincare_preferences") or DEFAULT_PREFERENCES["skincare_preferences"],
        },
        "saved_content": {
            "saved_hairstyles": saved_hairstyles,
            "saved_outfits": saved_outfits,
            "saved_tryons": saved_tryons,
            "saved_skincare_routines": saved_skincare_routines,
        },
        "personalization_enabled": profile.get("personalization_enabled", True),
    }


async def build_personalization_context(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Generates structured, domain-isolated personalization context for AI requests.
    Respects personalization toggle and explicit user priority override.
    """
    user_id, db = _parse_user_and_db(args, kwargs)
    domain = kwargs.get("domain")
    current_request = kwargs.get("current_request")

    for arg in args:
        if isinstance(arg, str) and arg != user_id and not domain:
            domain = arg

    profile = await _safe_find_one(getattr(db, "profiles", None), {"user_id": user_id}, {"_id": 0}) or {}
    personalization_enabled = profile.get("personalization_enabled", True)

    # If personalization is explicitly turned OFF by user:
    if not personalization_enabled:
        context: Dict[str, Any] = {
            "personalization_enabled": False,
            "domain": domain,
            "current_request": current_request,
            "instruction": "Personalization is disabled by user. Base advice ONLY on current explicit request inputs without utilizing saved profile history.",
            "profile_context": None,
        }
        return sanitize_private_fields(context)

    # Personalization is ON: build domain-specific relevant context
    domain_context: Dict[str, Any] = {}

    if domain == "hairstyle":
        domain_context = {
            "hair_texture": profile.get("hair_texture") or profile.get("hair_type"),
            "hair_length": profile.get("hair_length"),
            "hair_thickness": profile.get("hair_thickness"),
            "saved_hairstyle_preference": profile.get("hairstyle_preference") or profile.get("appearance_preferences"),
            "hairstyle_preference": profile.get("hairstyle_preference"),
            "hairstyle_result": profile.get("hairstyle_result"),
        }
        # Check if face shape exists in recent scan
        recent_scan = await _safe_find_one(
            getattr(db, "skin_profiles", None), {"user_id": user_id}, {"_id": 0, "face_shape": 1}, sort=[("created_at", -1)]
        )
        if recent_scan and recent_scan.get("face_shape"):
            domain_context["face_shape"] = recent_scan["face_shape"]

    elif domain == "skincare":
        skincare_prefs = profile.get("skincare_preferences") or {}
        domain_context = {
            "skin_type": profile.get("skin_type"),
            "skin_tone": profile.get("skin_tone"),
            "undertone": profile.get("undertone"),
            "skincare_preferences": skincare_prefs,
            "fragrance_preference": skincare_prefs.get("fragrance_preference"),
            "avoided_ingredients": profile.get("avoided_products_or_ingredients") or skincare_prefs.get("avoided_ingredients", []),
            "specific_concerns": skincare_prefs.get("specific_concerns", []),
            "preferred_brands": profile.get("preferred_brands", []) or skincare_prefs.get("preferred_brands", []),
        }

    elif domain == "fashion":
        domain_context = {
            "preferred_styles": profile.get("preferred_styles") or profile.get("styles", []),
            "preferred_colors": profile.get("preferred_colors", []),
            "preferred_fit": profile.get("preferred_fit"),
            "preferred_occasions": profile.get("preferred_occasions", []),
            "fashion_budget": profile.get("fashion_budget") or profile.get("preferred_budget"),
            "preferred_brands": profile.get("preferred_fashion_brands") or profile.get("preferred_brands", []),
            "avoided_styles": profile.get("avoided_styles", []),
            "style_note": profile.get("style_note", ""),
        }

    elif domain == "fitness":
        target_mode = str(profile.get("nutrition_target_mode") or "ai_recommended")
        domain_context = {
            "age": profile.get("age"),
            "gender": profile.get("gender"),
            "height_cm": profile.get("height_cm"),
            "weight_kg": profile.get("weight_kg"),
            "activity_level": profile.get("activity_level"),
            "fitness_goal": profile.get("goal"),
            "fitness_preferences": profile.get("fitness_preferences", []),
            "nutrition_target_mode": target_mode,
        }
        if target_mode == "custom":
            custom_targets = {
                "calories": profile.get("custom_calorie_target"),
                "protein_g": profile.get("custom_protein_g"),
                "carbs_g": profile.get("custom_carbs_g"),
                "fat_g": profile.get("custom_fat_g"),
            }
            domain_context["custom_targets"] = custom_targets
            domain_context["active_nutrition_targets"] = custom_targets
            domain_context["user_constraints"] = [
                "User has explicitly set custom nutrition targets. "
                "Do NOT overwrite or contradict these user custom targets unless explicitly asked for advice."
            ]
            domain_context["nutrition_constraint"] = (
                "User has explicitly set custom nutrition targets. "
                "Do NOT overwrite or contradict these targets unless explicitly asked for advice."
            )

    else:
        domain_context = {
            "age": profile.get("age"),
            "gender": profile.get("gender"),
            "fitness_goal": profile.get("goal"),
            "likes": profile.get("likes", []),
            "dislikes": profile.get("dislikes", []),
            "preferred_styles": profile.get("preferred_styles") or profile.get("styles", []),
        }

    context = {
        "personalization_enabled": True,
        "domain": domain,
        "priority_order": [
            "1. Current explicit user request (HIGHEST PRIORITY - overrides saved preferences)",
            "2. Current explicit preference",
            "3. Saved VYBE profile preference",
            "4. General AI recommendation",
        ],
        "current_request": current_request,
        "profile_context": domain_context,
        "instruction": "CRITICAL: If the current explicit user request conflicts with saved profile preferences, the CURRENT USER REQUEST MUST PREVAIL completely.",
    }

    # Merge domain_context directly for top-level convenience
    for k, v in domain_context.items():
        if k not in context:
            context[k] = v

    return sanitize_private_fields(context)


def format_gemini_context_prompt(context: Dict[str, Any], base_prompt: str = "") -> str:
    """Prepends normalized personalization rules and domain context to a Gemini prompt string."""
    domain = (context.get("domain") or "GENERAL").upper()
    enabled = context.get("personalization_enabled", True)

    lines = []
    lines.append(f"=== PERSONALIZED PROFILE CONTEXT (DOMAIN: {domain}) ===")
    if not enabled:
        lines.append("PERSONALIZATION IS DISABLED BY USER.")
        lines.append("Do NOT use any prior saved user profile preferences. Base advice ONLY on current explicit request inputs.")
        if context.get("current_request"):
            lines.append(f"Current Explicit Request: {json.dumps(context['current_request'])}")
    else:
        lines.append("PRIORITY HIERARCHY:")
        lines.append("1. Current explicit user request (HIGHEST PRIORITY - ALWAYS OVERRIDES saved profile preferences)")
        lines.append("2. Current explicit preference")
        lines.append("3. Saved VYBE profile preference")
        lines.append("4. General AI recommendation")
        lines.append("")
        lines.append("Tailor recommendations according to the user's saved profile, but remember: Current explicit user inputs ALWAYS OVERRIDE saved profile preferences.")
        if context.get("current_request"):
            lines.append(f"Current Explicit Request (HIGHEST PRIORITY): {json.dumps(context['current_request'])}")
        if context.get("profile_context"):
            lines.append(f"Saved Profile Context: {json.dumps(context['profile_context'])}")

    lines.append("=== END PERSONALIZATION CONTEXT ===")
    lines.append("")
    if base_prompt:
        lines.append(base_prompt)

    return "\n".join(lines)


async def reset_personalization_data(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Resets personalization preferences back to neutral defaults without deleting user account or basic details."""
    user_id, db = _parse_user_and_db(args, kwargs)

    reset_fields = {
        "personalization_enabled": True,
        "likes": [],
        "dislikes": [],
        "preferred_budget": "mid_range",
        "preferred_brands": [],
        "avoided_products_or_ingredients": [],
        "styles": [],
        "preferred_styles": [],
        "preferred_colors": [],
        "preferred_fit": "Relaxed",
        "preferred_occasions": [],
        "fashion_budget": "mid_range",
        "preferred_fashion_brands": [],
        "avoided_styles": [],
        "style_note": "",
        "appearance_preferences": "",
        "hairstyle_preference": "",
        "fitness_preferences": [],
        "skincare_preferences": DEFAULT_PREFERENCES["skincare_preferences"],
    }

    profiles_coll = getattr(db, "profiles", None)
    if profiles_coll is not None and hasattr(profiles_coll, "update_one"):
        up_res = profiles_coll.update_one({"user_id": user_id}, {"$set": reset_fields}, upsert=True)
        if asyncio.iscoroutine(up_res) or hasattr(up_res, "__await__"):
            await up_res

    return await get_full_profile(user_id, db)
