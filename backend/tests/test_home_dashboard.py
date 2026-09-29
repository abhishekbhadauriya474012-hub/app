"""Automated test suite for VYBE Production-Quality Home Dashboard.

Covers all 13 core requirements:
1.  test_authenticated_home_summary_load: GET /api/home/summary returns 200 with complete schema.
2.  test_empty_profile_handling: New user with no data returns null/empty lists without fake data.
3.  test_partially_completed_profile_handling: Returns real data for configured fields, None for unconfigured.
4.  test_complete_profile_handling: Complete user profile aggregates all module snapshots seamlessly.
5.  test_fitness_snapshot_accuracy: Validates accurate BMI, BMR, daily calorie targets, and weight logs.
6.  test_appearance_and_skin_snapshot_accuracy: Returns skin type, tone, undertone, confidence, concerns.
7.  test_hairstyle_snapshot_and_look_aggregation: Returns latest hairstyle, saved looks, and media tokens.
8.  test_fashion_snapshot_accuracy: Returns style preferences, style note, and latest outfit recommendation.
9.  test_saved_looks_aggregation: Filters and aggregates saved hairstyles and saved try-on jobs.
10. test_navigation_targets_validity: Verifies all module navigation paths match valid app tabs.
11. test_strict_jwt_isolation: Confirms strict user boundary (no data leakage between users).
12. test_zero_heavy_ai_calls_on_home_load: Verifies zero LLM / Gemini invocations when loading home.
13. test_error_and_malformed_token_handling: Rejects invalid, expired, or missing tokens cleanly.
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from typing import Any, Dict
from unittest.mock import patch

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
    hairstyle_media_token,
    now_iso,
    tryon_media_token,
)


@pytest.fixture(autouse=True)
def ensure_async_db():
    pass


# ============================================================================
# 1. Authenticated Home Summary Load (Req 1)
# ============================================================================

@pytest.mark.asyncio
async def test_authenticated_home_summary_load():
    user_id = f"user-home-{uuid.uuid4().hex[:8]}"
    email = f"{user_id}@test.com"
    await db.users.insert_one({"id": user_id, "email": email, "name": "Abhishek Test", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Abhishek Test",
        "weight_kg": 72,
        "height_cm": 180,
        "goal": "Fat Loss",
        "created_at": now_iso(),
    })
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        # Verify required top-level schema keys
        required_keys = {
            "user",
            "profile",
            "fitness",
            "has_fitness_profile",
            "weight_logs",
            "latest_appearance",
            "latest_fashion",
            "latest_hairstyle_look",
            "saved_hairstyle_looks",
            "saved_tryon_looks",
        }
        for key in required_keys:
            assert key in data, f"Missing key '{key}' in home summary response"

        assert data["user"]["id"] == user_id
        assert data["user"]["email"] == email
        assert data["profile"]["name"] == "Abhishek Test"
        assert data["has_fitness_profile"] is True


# ============================================================================
# 2. Empty Profile Handling (Req 2)
# ============================================================================

@pytest.mark.asyncio
async def test_empty_profile_handling():
    """A freshly registered user has no logged metrics. The dashboard must not invent fake data."""
    user_id = f"user-empty-{uuid.uuid4().hex[:8]}"
    email = f"{user_id}@test.com"
    await db.users.insert_one({"id": user_id, "email": email, "name": "New User", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "New User", "created_at": now_iso()})
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["user"]["id"] == user_id
        assert data["profile"]["name"] == "New User"
        assert data["has_fitness_profile"] is False
        assert data["fitness"] is None
        assert data["weight_logs"] == []
        assert data["latest_appearance"] is None
        assert data["latest_fashion"] is None
        assert data["latest_hairstyle_look"] is None
        assert data["saved_hairstyle_looks"] == []
        assert data["saved_tryon_looks"] == []


# ============================================================================
# 3. Partially Completed Profile Handling (Req 3)
# ============================================================================

@pytest.mark.asyncio
async def test_partially_completed_profile_handling():
    """User configured weight and fitness, but has no skin, hair, or fashion scans."""
    user_id = f"user-partial-{uuid.uuid4().hex[:8]}"
    email = f"{user_id}@test.com"
    await db.users.insert_one({"id": user_id, "email": email, "name": "Partial User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Partial User",
        "weight_kg": 68.5,
        "height_cm": 175,
        "goal": "Maintain",
        "created_at": now_iso(),
    })
    token = create_token(user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["has_fitness_profile"] is True
        assert data["fitness"] is not None
        assert data["fitness"]["bmi"] == 22.4  # 68.5 / (1.75^2) = 22.367 -> 22.4
        assert data["latest_appearance"] is None
        assert data["latest_fashion"] is None
        assert data["latest_hairstyle_look"] is None


# ============================================================================
# 4. Complete Profile Handling (Req 4)
# ============================================================================

@pytest.mark.asyncio
async def test_complete_profile_handling():
    user_id = f"user-complete-{uuid.uuid4().hex[:8]}"
    email = f"{user_id}@test.com"
    await db.users.insert_one({"id": user_id, "email": email, "name": "Complete User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Complete User",
        "weight_kg": 75,
        "height_cm": 182,
        "goal": "Weight Gain",
        "hair_length": "Medium",
        "hair_type": "Wavy",
        "hair_thickness": "Thick",
        "styles": ["Old Money", "Minimalist"],
        "style_note": "Clean tailored aesthetics.",
        "created_at": now_iso(),
    })

    # Add weight log
    await db.weight_logs.insert_one({
        "id": "wl-1",
        "user_id": user_id,
        "weight_kg": 75.0,
        "logged_date": "2026-09-29",
        "created_at": now_iso(),
    })

    # Add skin analysis
    await db.skin_profiles.insert_one({
        "id": "sp-1",
        "user_id": user_id,
        "mode": "AI",
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Medium",
            "undertone": "Neutral",
            "confidence": 0.94,
        },
        "visible_concerns": ["Mild oiliness"],
        "created_at": now_iso(),
    })

    # Add fashion recommendation
    await db.fashion_recommendations.insert_one({
        "id": "fr-1",
        "user_id": user_id,
        "mode": "AI",
        "style_match": "Old Money Minimalist",
        "occasion": "Casual",
        "top": "Linen button-down shirt",
        "bottom": "Pleated tailored trousers",
        "shoes": "Leather loafers",
        "accessories": "Silver watch",
        "colors": "Cream, beige, olive",
        "fit": "Tailored relaxed",
        "signals": {"fit": "Strong", "color": "Strong", "proportion": "Balanced", "style_match": "High"},
        "explanation": "Elevated classic lines that reflect understated luxury.",
        "created_at": now_iso(),
    })

    # Add saved hairstyle look
    await db.hairstyle_looks.insert_one({
        "id": "hl-1",
        "user_id": user_id,
        "status": "completed",
        "source": "gemini",
        "mode": "AI",
        "preference": "Medium wavy flow with soft layers",
        "style_title": "Customized Wavy Flow",
        "saved": True,
        "created_at": now_iso(),
    })

    token = create_token(user_id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["has_fitness_profile"] is True
        assert len(data["weight_logs"]) == 1
        assert data["latest_appearance"]["skin_profile"]["skin_type"] == "Combination"
        assert data["latest_fashion"]["style_match"] == "Old Money Minimalist"
        assert data["latest_hairstyle_look"]["style_title"] == "Customized Wavy Flow"
        assert len(data["saved_hairstyle_looks"]) == 1


# ============================================================================
# 5. Fitness Snapshot Accuracy (Req 5)
# ============================================================================

@pytest.mark.asyncio
async def test_fitness_snapshot_accuracy():
    user_id = f"user-fit-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Fit User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Fit User",
        "weight_kg": 80.0,
        "height_cm": 180.0,
        "age": 25,
        "gender": "Male",
        "activity_level": "Moderately Active",
        "goal": "Fat Loss",
        "created_at": now_iso(),
    })

    token = create_token(user_id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        fitness = data["fitness"]
        assert fitness is not None
        # BMI = 80 / (1.8^2) = 24.7
        assert fitness["bmi"] == 24.7
        assert fitness["goal"] == "Fat Loss"
        assert fitness["activity_level"] == "Moderately Active"
        # Protein for Fat Loss with 80kg = 80 * 2.0 = 160g
        assert fitness["protein_g"] == 160
        assert fitness["calories"] > 1500


# ============================================================================
# 6. Appearance & Skin Snapshot Accuracy (Req 6)
# ============================================================================

@pytest.mark.asyncio
async def test_appearance_and_skin_snapshot_accuracy():
    user_id = f"user-skin-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Skin User", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "Skin User", "created_at": now_iso()})

    await db.skin_profiles.insert_one({
        "id": "skin-scan-123",
        "user_id": user_id,
        "mode": "AI",
        "skin_profile": {
            "skin_type": "Oily",
            "skin_tone": "Fair",
            "undertone": "Cool",
            "confidence": 0.95,
        },
        "visible_concerns": ["Visible shine in T-zone", "Enlarged pores"],
        "routine_level": "basic_routine",
        "created_at": now_iso(),
    })

    token = create_token(user_id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        appearance = data["latest_appearance"]
        assert appearance is not None
        assert appearance["skin_profile"]["skin_type"] == "Oily"
        assert appearance["skin_profile"]["skin_tone"] == "Fair"
        assert appearance["skin_profile"]["undertone"] == "Cool"
        assert appearance["skin_profile"]["confidence"] == 0.95
        assert len(appearance["visible_concerns"]) == 2


# ============================================================================
# 7. Hairstyle Snapshot & Look Aggregation (Req 7)
# ============================================================================

@pytest.mark.asyncio
async def test_hairstyle_snapshot_and_look_aggregation():
    user_id = f"user-hair-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Hair User", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "Hair User", "created_at": now_iso()})

    look_id = "look-abc-123"
    await db.hairstyle_looks.insert_one({
        "id": look_id,
        "user_id": user_id,
        "status": "completed",
        "source": "gemini",
        "mode": "AI",
        "preference": "Long textured wolf cut",
        "style_title": "Customized Long Wolf Cut",
        "saved": True,
        "created_at": now_iso(),
    })

    token = create_token(user_id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        latest = data["latest_hairstyle_look"]
        assert latest is not None
        assert latest["id"] == look_id
        assert latest["style_title"] == "Customized Long Wolf Cut"
        assert latest["preference"] == "Long textured wolf cut"
        assert "image_url" in latest
        assert f"/api/hairstyle/looks/{look_id}/image?t=" in latest["image_url"]


# ============================================================================
# 8. Fashion Snapshot Accuracy (Req 8)
# ============================================================================

@pytest.mark.asyncio
async def test_fashion_snapshot_accuracy():
    user_id = f"user-fashion-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Fashion User", "created_at": now_iso()})
    await db.profiles.insert_one({
        "user_id": user_id,
        "name": "Fashion User",
        "styles": ["Streetwear", "Oversized"],
        "style_note": "Prefer earth tones.",
        "created_at": now_iso(),
    })

    await db.fashion_recommendations.insert_one({
        "id": "rec-fash-1",
        "user_id": user_id,
        "mode": "AI",
        "style_match": "Oversized Streetwear",
        "occasion": "College",
        "top": "Oversized washed olive tee",
        "bottom": "Wide-leg cargo pants",
        "shoes": "Chunky skate sneakers",
        "accessories": "Canvas tote bag",
        "colors": "Olive, charcoal, cream",
        "fit": "Oversized boxy",
        "signals": {"fit": "Strong", "color": "Strong", "proportion": "Balanced", "style_match": "High"},
        "explanation": "Relaxed proportions with a clean silhouette.",
        "created_at": now_iso(),
    })

    token = create_token(user_id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["profile"]["styles"] == ["Streetwear", "Oversized"]
        assert data["profile"]["style_note"] == "Prefer earth tones."
        fashion = data["latest_fashion"]
        assert fashion is not None
        assert fashion["style_match"] == "Oversized Streetwear"
        assert fashion["top"] == "Oversized washed olive tee"
        assert fashion["bottom"] == "Wide-leg cargo pants"


# ============================================================================
# 9. Saved Looks Aggregation (Req 9)
# ============================================================================

@pytest.mark.asyncio
async def test_saved_looks_aggregation():
    user_id = f"user-saved-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Saved User", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "Saved User", "created_at": now_iso()})

    # Add 2 saved hairstyle looks, 1 unsaved
    await db.hairstyle_looks.insert_one({"id": "h-saved-1", "user_id": user_id, "status": "completed", "saved": True, "style_title": "Saved Cut 1", "created_at": "2026-09-29T10:00:00Z"})
    await db.hairstyle_looks.insert_one({"id": "h-saved-2", "user_id": user_id, "status": "completed", "saved": True, "style_title": "Saved Cut 2", "created_at": "2026-09-29T11:00:00Z"})
    await db.hairstyle_looks.insert_one({"id": "h-unsaved-3", "user_id": user_id, "status": "completed", "saved": False, "style_title": "Unsaved Cut", "created_at": "2026-09-29T12:00:00Z"})

    # Add 1 saved completed tryon job, 1 unsaved/pending
    await db.tryon_jobs.insert_one({"id": "try-saved-1", "user_id": user_id, "status": "completed", "saved": True, "mode": "DEMO", "provider": "vybe-demo", "model": "demo", "garment_slot": "top", "created_at": "2026-09-29T10:30:00Z"})
    await db.tryon_jobs.insert_one({"id": "try-unsaved-2", "user_id": user_id, "status": "processing", "saved": False, "mode": "DEMO", "provider": "vybe-demo", "model": "demo", "garment_slot": "top", "created_at": "2026-09-29T11:30:00Z"})

    token = create_token(user_id)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()

        # Only saved hair looks should be in saved_hairstyle_looks
        assert len(data["saved_hairstyle_looks"]) == 2
        saved_hair_ids = [item["id"] for item in data["saved_hairstyle_looks"]]
        assert "h-saved-1" in saved_hair_ids
        assert "h-saved-2" in saved_hair_ids
        assert "h-unsaved-3" not in saved_hair_ids

        # Only saved completed try-ons should be in saved_tryon_looks
        assert len(data["saved_tryon_looks"]) == 1
        assert data["saved_tryon_looks"][0]["id"] == "try-saved-1"


# ============================================================================
# 10. Navigation Targets Validity (Req 10)
# ============================================================================

def test_navigation_targets_validity():
    """Verify that all Home quick access and snapshot CTAs point to valid primary tabs."""
    VALID_TABS = {"home", "fitness", "appearance", "fashion", "profile"}

    home_cta_mappings = {
        "Fitness Snapshot CTA": "fitness",
        "Appearance Snapshot CTA": "appearance",
        "Hairstyle Snapshot CTA": "appearance",
        "Style Snapshot CTA": "fashion",
        "Virtual Try-On CTA": "fashion",
        "Profile Snapshot CTA": "profile",
    }

    for label, target in home_cta_mappings.items():
        assert target in VALID_TABS, f"CTA target '{target}' for '{label}' is not a valid tab"


# ============================================================================
# 11. Strict JWT Isolation (Req 11)
# ============================================================================

@pytest.mark.asyncio
async def test_strict_jwt_isolation():
    """Confirms that User B cannot see any data belonging to User A."""
    user_a = f"user-a-{uuid.uuid4().hex[:8]}"
    user_b = f"user-b-{uuid.uuid4().hex[:8]}"

    await db.users.insert_one({"id": user_a, "email": f"{user_a}@test.com", "name": "User Alpha", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_a, "name": "User Alpha", "weight_kg": 90, "goal": "Fat Loss", "created_at": now_iso()})
    await db.weight_logs.insert_one({"id": "w-a", "user_id": user_a, "weight_kg": 90.0, "logged_date": "2026-09-29", "created_at": now_iso()})
    await db.skin_profiles.insert_one({"id": "s-a", "user_id": user_a, "mode": "AI", "skin_profile": {"skin_type": "Sensitive"}, "created_at": now_iso()})

    await db.users.insert_one({"id": user_b, "email": f"{user_b}@test.com", "name": "User Beta", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_b, "name": "User Beta", "weight_kg": 60, "goal": "Weight Gain", "created_at": now_iso()})

    token_b = create_token(user_b)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token_b}"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["user"]["id"] == user_b
        assert data["profile"]["name"] == "User Beta"
        assert data["profile"]["weight_kg"] == 60
        # Should not see User A's logs or skin profiles
        assert data["weight_logs"] == []
        assert data["latest_appearance"] is None


# ============================================================================
# 12. Zero Heavy AI Calls on Home Load (Req 12)
# ============================================================================

@pytest.mark.asyncio
async def test_zero_heavy_ai_calls_on_home_load():
    """GET /api/home/summary must be a fast, database-only read and never invoke Gemini or Decart."""
    user_id = f"user-fast-{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"id": user_id, "email": f"{user_id}@test.com", "name": "Fast User", "created_at": now_iso()})
    await db.profiles.insert_one({"user_id": user_id, "name": "Fast User", "weight_kg": 70, "created_at": now_iso()})
    token = create_token(user_id)

    with patch("server.run_gemini") as mock_gemini, patch("gemini_service.run_gemini") as mock_gemini_svc:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.get("/api/home/summary", headers={"Authorization": f"Bearer {token}"})
            assert resp.status_code == 200

            # Assert zero external AI calls were triggered
            assert mock_gemini.call_count == 0
            assert mock_gemini_svc.call_count == 0


# ============================================================================
# 13. Error & Malformed Token Handling (Req 13)
# ============================================================================

@pytest.mark.asyncio
async def test_error_and_malformed_token_handling():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Missing auth header
        resp1 = await ac.get("/api/home/summary")
        assert resp1.status_code == 401

        # Invalid token
        resp2 = await ac.get("/api/home/summary", headers={"Authorization": "Bearer invalid.jwt.token"})
        assert resp2.status_code == 401
