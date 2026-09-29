"""Automated test suite for VYBE Centralized Personal AI Profile.

Covers all 18 required test specifications:
1.  test_profile_creation: Profile initialized on registration / initial load with defaults.
2.  test_profile_retrieval: GET /api/profile returns complete 7-section profile structure.
3.  test_profile_editing: PUT /api/profile allows partial or complete updates cleanly.
4.  test_fitness_data_integration: Syncs goal, activity level, calorie/macro calculation targets.
5.  test_skin_profile_integration: Syncs skin type, tone, undertone, and visible concerns.
6.  test_hairstyle_preference_integration: Syncs hair texture, length, thickness, style preference.
7.  test_fashion_preference_integration: Syncs styles, colors, fit, occasions, budget, brands, notes.
8.  test_skincare_preference_integration: Syncs skincare preferences, concerns, avoided ingredients.
9.  test_saved_looks_aggregation: Aggregates saved hairstyles, outfits, and virtual try-ons without duplicating media.
10. test_personalization_context_generation: build_personalization_context generates rich domain context.
11. test_relevant_context_filtering_per_domain: Hairstyle, Skincare, Fashion, Fitness each only receive relevant subsets.
12. test_personalization_toggle_on_behavior: Personalization ON instructs AI to tailor output to user profile.
13. test_personalization_toggle_off_behavior: Personalization OFF suppresses saved profile context and enforces generic AI response.
14. test_current_user_request_overrides_saved_preference: Explicit user request takes highest priority in context prompt.
15. test_strict_jwt_isolation: User A cannot read, edit, or access User B's profile or personalization data.
16. test_profile_reset_and_personalization_delete: DELETE /api/profile/personalization resets preferences while keeping basic account.
17. test_no_precise_location_in_gemini_context: GPS coordinates (lat, lng) and precise location are sanitized/excluded from AI prompt.
18. test_no_secrets_in_gemini_context: Passwords, tokens, API keys, and hashes are strictly stripped from all personalization contexts.
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from typing import Any, Dict

import pytest
from httpx import ASGITransport, AsyncClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from server import (
    app,
    client,
    create_token,
    db,
    fitness_calculations,
    get_profile,
    now_iso,
)
from personalization_service import (
    build_personalization_context,
    format_gemini_context_prompt,
    get_full_profile,
    reset_personalization_data,
    sanitize_private_fields,
)


@pytest.fixture(autouse=True)
def ensure_async_db():
    pass


# ============================================================================
# 1. Profile Creation
# ============================================================================
@pytest.mark.asyncio
async def test_profile_creation():
    user_id = f"user-prof-create-{uuid.uuid4().hex[:8]}"
    email = f"{user_id}@test.com"
    await db.users.insert_one({"id": user_id, "email": email, "name": "New User", "created_at": now_iso()})
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["user"]["id"] == user_id
        assert data["full_profile"]["personalization_enabled"] is True
        assert "basic" in data["full_profile"]
        assert "appearance" in data["full_profile"]
        assert "fashion" in data["full_profile"]


# ============================================================================
# 2. Profile Retrieval (GET /api/profile)
# ============================================================================
@pytest.mark.asyncio
async def test_profile_retrieval():
    user_id = f"user-prof-get-{uuid.uuid4().hex[:8]}"
    email = f"{user_id}@test.com"
    await db.users.insert_one({"id": user_id, "email": email, "name": "Abhishek Test", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Abhishek Test",
        "age": 22,
        "gender": "male",
        "height_cm": 182,
        "weight_kg": 75,
        "goal": "Fat Loss",
        "skin_type": "Combination",
        "skin_tone": "Medium",
        "undertone": "Warm",
        "hair_texture": "Wavy",
        "hair_length": "Medium",
        "hair_thickness": "Thick",
        "preferred_styles": ["Old Money", "Minimalist"],
        "preferred_colors": ["Navy", "White"],
        "personalization_enabled": True,
        "created_at": now_iso(),
    })
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert "user" in data
        assert "profile" in data
        assert "full_profile" in data
        assert "fitness" in data

        full = data["full_profile"]
        assert full["basic"]["name"] == "Abhishek Test"
        assert full["basic"]["age"] == 22
        assert full["appearance"]["skin_type"] == "Combination"
        assert full["appearance"]["hair_texture"] == "Wavy"
        assert "Old Money" in full["fashion"]["preferred_styles"]
        assert full["personalization_enabled"] is True


# ============================================================================
# 3. Profile Editing (PUT /api/profile)
# ============================================================================
@pytest.mark.asyncio
async def test_profile_editing():
    user_id = f"user-prof-edit-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Original Name", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "Original Name", "weight_kg": 70, "created_at": now_iso()})
    token = create_token(user_id)

    update_payload = {
        "name": "Updated Abhishek",
        "age": 23,
        "gender": "male",
        "height_cm": 183,
        "weight_kg": 74,
        "goal": "Weight Gain",
        "activity_level": "Moderately Active",
        "skin_type": "Oily",
        "hair_texture": "Curly",
        "preferred_styles": ["Streetwear", "Oversized"],
        "fashion_budget": "$$$ (Premium)",
        "likes": ["Layered cuts", "Oversized hoodies"],
        "dislikes": ["Skinny jeans", "Heavy fragrances"],
        "personalization_enabled": True,
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.put("/api/profile", json=update_payload, headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["profile"]["name"] == "Updated Abhishek"
        assert data["profile"]["weight_kg"] == 74
        assert data["profile"]["goal"] == "Weight Gain"
        assert data["profile"]["skin_type"] == "Oily"
        assert data["profile"]["hair_texture"] == "Curly"
        assert "Streetwear" in data["profile"]["preferred_styles"]
        assert "Layered cuts" in data["profile"]["likes"]


# ============================================================================
# 4. Fitness Data Integration & Macro Calculations
# ============================================================================
@pytest.mark.asyncio
async def test_fitness_data_integration():
    user_id = f"user-prof-fit-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Fit User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Fit User",
        "gender": "male",
        "age": 25,
        "weight_kg": 80,
        "height_cm": 180,
        "goal": "Fat Loss",
        "activity_level": "Moderately Active",
        "created_at": now_iso(),
    })
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        fitness = data["fitness"]
        assert fitness["bmi"] > 0
        assert fitness["calories"] > 0
        assert fitness["protein_g"] > 0
        assert fitness["carbs_g"] > 0
        assert fitness["fat_g"] > 0


# ============================================================================
# 5. Skin Profile Integration
# ============================================================================
@pytest.mark.asyncio
async def test_skin_profile_integration():
    user_id = f"user-prof-skin-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Skin User", "created_at": now_iso()})

    # Save a skin analysis
    await db.skin_profiles.insert_one({
        "user_id": user_id,
        "skin_type": "Sensitive",
        "skin_tone": "Fair",
        "undertone": "Cool",
        "confidence": 0.94,
        "concerns": ["Redness", "Dehydration"],
        "created_at": now_iso(),
    })
    await db.profiles.insert_one({
        "user_id": user_id,
        "skin_type": "Sensitive",
        "skin_tone": "Fair",
        "undertone": "Cool",
        "created_at": now_iso(),
    })

    full = await get_full_profile(user_id, db=db)
    assert full["appearance"]["skin_type"] == "Sensitive"
    assert full["appearance"]["skin_tone"] == "Fair"
    assert full["appearance"]["undertone"] == "Cool"
    assert full["appearance"]["latest_skin_analysis"] is not None
    assert full["appearance"]["latest_skin_analysis"]["confidence"] == 0.94


# ============================================================================
# 6. Hairstyle Preference Integration
# ============================================================================
@pytest.mark.asyncio
async def test_hairstyle_preference_integration():
    user_id = f"user-prof-hair-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Hair User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "hair_texture": "Wavy",
        "hair_length": "Long",
        "hair_thickness": "Thick",
        "hairstyle_preference": "Wolf cut with textured curtain bangs",
        "hairstyle_result": "Textured Modern Wolf Cut",
        "created_at": now_iso(),
    })

    context = await build_personalization_context(user_id, domain="hairstyle", db=db)
    assert context["hair_texture"] == "Wavy"
    assert context["hair_length"] == "Long"
    assert context["hair_thickness"] == "Thick"
    assert context["saved_hairstyle_preference"] == "Wolf cut with textured curtain bangs"


# ============================================================================
# 7. Fashion Preference Integration
# ============================================================================
@pytest.mark.asyncio
async def test_fashion_preference_integration():
    user_id = f"user-prof-fash-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Fashion User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "preferred_styles": ["Old Money", "Quiet Luxury", "Classic"],
        "preferred_colors": ["Navy", "Olive", "Off-White"],
        "preferred_fit": "Tailored",
        "preferred_occasions": ["Date", "Formal"],
        "fashion_budget": "$$$ (Premium)",
        "preferred_fashion_brands": ["Massimo Dutti", "Uniqlo"],
        "avoided_styles": ["Skinny fit", "Graphic neon"],
        "style_note": "Prefer clean structured silhouettes without loud logos",
        "created_at": now_iso(),
    })

    context = await build_personalization_context(user_id, domain="fashion", db=db)
    assert "Old Money" in context["preferred_styles"]
    assert "Navy" in context["preferred_colors"]
    assert context["preferred_fit"] == "Tailored"
    assert "Massimo Dutti" in context["preferred_brands"]
    assert "Skinny fit" in context["avoided_styles"]
    assert "clean structured silhouettes" in context["style_note"]


# ============================================================================
# 8. Skincare Preference Integration
# ============================================================================
@pytest.mark.asyncio
async def test_skincare_preference_integration():
    user_id = f"user-prof-skinc-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Skincare User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "skin_type": "Dry",
        "skin_tone": "Medium",
        "avoided_products_or_ingredients": ["Denatured alcohol", "Essential oils"],
        "skincare_preferences": {
            "routine_complexity": "minimal",
            "budget": "budget_friendly",
            "product_types": ["Gel", "Cream"],
            "fragrance_preference": "fragrance_free",
            "active_ingredients_experience": "beginner",
            "specific_concerns": ["Barrier repair", "Hydration"],
        },
        "created_at": now_iso(),
    })

    context = await build_personalization_context(user_id, domain="skincare", db=db)
    assert context["skin_type"] == "Dry"
    assert context["fragrance_preference"] == "fragrance_free"
    assert "Denatured alcohol" in context["avoided_ingredients"]
    assert "Barrier repair" in context["specific_concerns"]


# ============================================================================
# 9. Saved Looks Aggregation
# ============================================================================
@pytest.mark.asyncio
async def test_saved_looks_aggregation():
    user_id = f"user-prof-saved-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Saved Content User", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "Saved Content User", "created_at": now_iso()})

    # Add 1 saved hairstyle look
    await db.hairstyle_looks.insert_one({
        "id": "look-1",
        "user_id": user_id,
        "style_title": "Classic Textured Quiff",
        "preference": "Textured quiff",
        "saved": True,
        "created_at": now_iso(),
    })
    # Add 1 unsaved hairstyle look (should NOT appear)
    await db.hairstyle_looks.insert_one({
        "id": "look-2",
        "user_id": user_id,
        "style_title": "Unsaved Buzz",
        "preference": "Buzz",
        "saved": False,
        "created_at": now_iso(),
    })
    # Add 1 saved try-on job
    await db.tryon_jobs.insert_one({
        "id": "tryon-1",
        "user_id": user_id,
        "preference": "Navy Linen Blazer",
        "garment_slot": "top",
        "saved": True,
        "created_at": now_iso(),
    })
    # Add 1 outfit recommendation
    await db.fashion_recommendations.insert_one({
        "user_id": user_id,
        "top": "Cream Cable Knit",
        "style_match": "Old Money",
        "saved": True,
        "created_at": now_iso(),
    })

    full = await get_full_profile(user_id, db=db)
    saved = full["saved_content"]
    assert len(saved["saved_hairstyles"]) == 1
    assert saved["saved_hairstyles"][0]["id"] == "look-1"
    assert len(saved["saved_tryons"]) == 1
    assert saved["saved_tryons"][0]["id"] == "tryon-1"
    assert len(saved["saved_outfits"]) == 1


# ============================================================================
# 10. Personalization Context Generation
# ============================================================================
@pytest.mark.asyncio
async def test_personalization_context_generation():
    user_id = f"user-prof-ctx-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Context User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "preferred_styles": ["Smart Casual"],
        "hair_texture": "Straight",
        "skin_type": "Combination",
        "personalization_enabled": True,
        "created_at": now_iso(),
    })

    ctx = await build_personalization_context(user_id, domain="fashion", current_request={"occasion": "Work Meeting"}, db=db)
    assert ctx["domain"] == "fashion"
    assert ctx["personalization_enabled"] is True
    assert ctx["current_request"]["occasion"] == "Work Meeting"
    assert "Smart Casual" in ctx["preferred_styles"]

    prompt_snippet = format_gemini_context_prompt(ctx)
    assert "PERSONALIZED PROFILE CONTEXT (DOMAIN: FASHION)" in prompt_snippet
    assert "Current Explicit Request (HIGHEST PRIORITY)" in prompt_snippet
    assert "Work Meeting" in prompt_snippet


# ============================================================================
# 11. Relevant Context Filtering Per Domain
# ============================================================================
@pytest.mark.asyncio
async def test_relevant_context_filtering_per_domain():
    user_id = f"user-prof-filter-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Filter User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "hair_texture": "Curly",
        "skin_type": "Oily",
        "preferred_styles": ["Streetwear"],
        "goal": "Fat Loss",
        "created_at": now_iso(),
    })

    hair_ctx = await build_personalization_context(user_id, domain="hairstyle", db=db)
    assert "hair_texture" in hair_ctx
    assert "skin_type" not in hair_ctx
    assert "preferred_styles" not in hair_ctx

    skin_ctx = await build_personalization_context(user_id, domain="skincare", db=db)
    assert "skin_type" in skin_ctx
    assert "hair_texture" not in skin_ctx
    assert "preferred_styles" not in skin_ctx

    fash_ctx = await build_personalization_context(user_id, domain="fashion", db=db)
    assert "preferred_styles" in fash_ctx
    assert "hair_texture" not in fash_ctx
    assert "skin_type" not in fash_ctx


# ============================================================================
# 12. Personalization Toggle ON Behavior
# ============================================================================
@pytest.mark.asyncio
async def test_personalization_toggle_on_behavior():
    user_id = f"user-prof-on-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Toggle ON User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "preferred_styles": ["Minimalist"],
        "personalization_enabled": True,
        "created_at": now_iso(),
    })

    ctx = await build_personalization_context(user_id, domain="fashion", db=db)
    assert ctx["personalization_enabled"] is True
    assert "Minimalist" in ctx.get("preferred_styles", [])

    prompt = format_gemini_context_prompt(ctx)
    assert "Tailor recommendations according to the user's saved profile" in prompt


# ============================================================================
# 13. Personalization Toggle OFF Behavior
# ============================================================================
@pytest.mark.asyncio
async def test_personalization_toggle_off_behavior():
    user_id = f"user-prof-off-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Toggle OFF User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "preferred_styles": ["Old Money"],
        "personalization_enabled": False,
        "created_at": now_iso(),
    })

    ctx = await build_personalization_context(user_id, domain="fashion", current_request={"occasion": "Party"}, db=db)
    assert ctx["personalization_enabled"] is False
    assert "preferred_styles" not in ctx  # Suppressed when personalization is OFF

    prompt = format_gemini_context_prompt(ctx)
    assert "PERSONALIZATION IS DISABLED" in prompt
    assert "Do NOT use any prior saved user profile preferences" in prompt
    assert "Party" in prompt  # Only current explicit request is preserved


# ============================================================================
# 14. Current User Request Overrides Saved Preference
# ============================================================================
@pytest.mark.asyncio
async def test_current_user_request_overrides_saved_preference():
    user_id = f"user-prof-override-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Override User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "preferred_styles": ["Old Money", "Quiet Luxury"],
        "personalization_enabled": True,
        "created_at": now_iso(),
    })

    # Current explicit request asks for "Grunge" style for a "Rock Concert"
    current_req = {"style": "Grunge", "occasion": "Rock Concert"}
    ctx = await build_personalization_context(user_id, domain="fashion", current_request=current_req, db=db)
    prompt = format_gemini_context_prompt(ctx)

    # Context must clearly mandate that current request has top priority
    assert "PRIORITY HIERARCHY" in prompt
    assert "1. Current explicit user request (HIGHEST PRIORITY" in prompt
    assert "Current explicit user inputs ALWAYS OVERRIDE saved profile preferences" in prompt
    assert "Rock Concert" in prompt


# ============================================================================
# 15. Strict JWT User Isolation
# ============================================================================
@pytest.mark.asyncio
async def test_strict_jwt_isolation():
    user_a = f"user-iso-a-{uuid.uuid4().hex[:8]}"
    user_b = f"user-iso-b-{uuid.uuid4().hex[:8]}"

    await db.users.insert_one({"id": user_a, "email": f"{user_a}@test.com", "name": "User Alpha", "created_at": now_iso()})
    await db.users.insert_one({"id": user_b, "email": f"{user_b}@test.com", "name": "User Beta", "created_at": now_iso()})

    await db.profiles.insert_one({"user_id": user_a, "name": "User Alpha", "preferred_styles": ["Old Money"], "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_b, "name": "User Beta", "preferred_styles": ["Cyberpunk"], "created_at": now_iso()})

    token_a = create_token(user_a)
    token_b = create_token(user_b)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # User A gets profile
        resp_a = await ac.get("/api/profile", headers={"Authorization": f"Bearer {token_a}"})
        assert resp_a.status_code == 200
        data_a = resp_a.json()
        assert data_a["user"]["id"] == user_a
        assert data_a["profile"]["name"] == "User Alpha"
        assert "Old Money" in data_a["profile"]["preferred_styles"]
        assert "Cyberpunk" not in data_a["profile"].get("preferred_styles", [])

        # User B gets profile
        resp_b = await ac.get("/api/profile", headers={"Authorization": f"Bearer {token_b}"})
        assert resp_b.status_code == 200
        data_b = resp_b.json()
        assert data_b["user"]["id"] == user_b
        assert data_b["profile"]["name"] == "User Beta"
        assert "Cyberpunk" in data_b["profile"]["preferred_styles"]


# ============================================================================
# 16. Profile Reset and Personalization Delete
# ============================================================================
@pytest.mark.asyncio
async def test_profile_reset_and_personalization_delete():
    user_id = f"user-prof-reset-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Reset User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Reset User",
        "weight_kg": 75,
        "height_cm": 180,
        "preferred_styles": ["Y2K", "Grunge"],
        "likes": ["Spiky hair"],
        "dislikes": ["Formals"],
        "created_at": now_iso(),
    })
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Call DELETE /api/profile/personalization
        resp = await ac.delete("/api/profile/personalization", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["message"] == "Personalization preferences reset to neutral defaults"

        # Check that preferences are cleared but basic account attributes (name, weight, height) remain
        prof = data["profile"]
        assert prof["name"] == "Reset User"
        assert prof["weight_kg"] == 75
        assert prof["height_cm"] == 180
        assert prof.get("preferred_styles") == []
        assert prof.get("likes") == []
        assert prof.get("dislikes") == []


# ============================================================================
# 17. No Precise Location in Gemini Context
# ============================================================================
@pytest.mark.asyncio
async def test_no_precise_location_in_gemini_context():
    raw_data = {
        "user_id": "user-123",
        "name": "Abhishek",
        "skin_type": "Oily",
        "lat": 28.6139,
        "lng": 77.2090,
        "latitude": 28.6139,
        "longitude": 77.2090,
        "gps_coords": "28.6139,77.2090",
        "location": {"lat": 28.6139, "lng": 77.2090, "city": "New Delhi"},
    }

    sanitized = sanitize_private_fields(raw_data)
    assert "lat" not in sanitized
    assert "lng" not in sanitized
    assert "latitude" not in sanitized
    assert "longitude" not in sanitized
    assert "gps_coords" not in sanitized
    assert "skin_type" in sanitized

    # Check via build_personalization_context with location in request
    ctx = await build_personalization_context(
        "nonexistent-user", domain="fashion", current_request={"lat": 12.34, "style": "Casual"}, db=db
    )
    prompt = format_gemini_context_prompt(ctx)
    assert "12.34" not in prompt
    assert "lat" not in prompt


# ============================================================================
# 18. No Secrets in Gemini Context
# ============================================================================
@pytest.mark.asyncio
async def test_no_secrets_in_gemini_context():
    sensitive_dict = {
        "name": "Abhishek",
        "password": "SuperSecretPassword123!",
        "hashed_password": "$2b$12$e8Yk1l23...",
        "api_key": "AIzaSySecretApiKeyHere",
        "gemini_api_key": "AIzaSyAnotherSecretKey",
        "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
        "access_token": "bearer-token-12345",
        "secret": "my-app-secret",
        "hair_texture": "Wavy",
    }
    sanitized = sanitize_private_fields(sensitive_dict)

    for secret_key in ["password", "hashed_password", "api_key", "gemini_api_key", "token", "access_token", "secret"]:
        assert secret_key not in sanitized

    assert sanitized["hair_texture"] == "Wavy"
    assert sanitized["name"] == "Abhishek"
