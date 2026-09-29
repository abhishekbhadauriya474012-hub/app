"""Comprehensive test suite for VYBE Fitness Nutrition Target Control.

Covers all 16 required test scenarios:
1.  test_default_mode_is_ai_recommended: Newly registered or existing profile without mode defaults to 'ai_recommended'.
2.  test_custom_mode_saves_successfully: PUT /api/fitness/nutrition-targets persists custom targets and changes mode to 'custom'.
3.  test_custom_calories_and_macros_persist: Custom calorie, protein, carbs, and fat values persist cleanly in database.
4.  test_custom_targets_become_active_targets: When mode is 'custom', active_targets and top-level fitness fields reflect custom numbers.
5.  test_ai_recommendation_remains_available: In 'custom' mode, ai_recommended_targets is still computed and returned for reference.
6.  test_ai_recalculation_endpoint: POST /api/fitness/nutrition-targets/recalculate returns fresh AI targets without mutating mode.
7.  test_switch_to_ai_mode: Updating mode back to 'ai_recommended' makes AI targets active while preserving saved custom values.
8.  test_keep_custom_targets_after_recalculation: Custom targets and custom mode are preserved when user recalculates AI targets.
9.  test_weight_update_does_not_overwrite_custom_targets: Logging a new weight keeps custom numbers unchanged in custom mode.
10. test_weight_update_adjusts_ai_recommendations: Logging a new weight dynamically updates ai_recommended_targets.
11. test_macro_calorie_calculation_accuracy: macro_calories = (P * 4) + (C * 4) + (F * 9) and macro_difference calculated accurately.
12. test_macro_mismatch_warning: Significant mismatch (>150 kcal or >8%) flags has_macro_warning=True with warning message.
13. test_no_macro_warning_when_macros_align: Consistent macros (<=150 kcal diff) have has_macro_warning=False.
14. test_validation_bounds_rejected: Out of bounds values (<1000 or >6000 kcal, negative macros) return HTTP 422.
15. test_unauthorized_nutrition_targets: Requests without valid JWT return HTTP 401.
16. test_strict_jwt_isolation: User A cannot read or modify User B's nutrition targets.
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
    create_token,
    db,
    fitness_calculations,
    get_profile,
    now_iso,
)
from personalization_service import (
    build_personalization_context,
    get_full_profile,
)


@pytest.fixture(autouse=True)
def ensure_async_db():
    pass


async def _create_test_user(name: str = "Test User", weight_kg: float = 75.0) -> Dict[str, Any]:
    uid = str(uuid.uuid4())
    email = f"nutri_{uid[:8]}@vybe-fitness.test"
    user_doc = {
        "id": uid,
        "email": email,
        "name": name,
        "password_hash": "mockhash",
        "created_at": now_iso(),
    }
    await db.users.insert_one(user_doc)
    profile_doc = {
        "user_id": uid,
        "name": name,
        "age": 25,
        "gender": "male",
        "height_cm": 180,
        "weight_kg": weight_kg,
        "activity_level": "Moderately Active",
        "goal": "Fat Loss",
        "created_at": now_iso(),
    }
    await db.profiles.insert_one(profile_doc)
    token = create_token(uid)
    return {"id": uid, "email": email, "name": name, "token": token}


# ============================================================================
# 1. Default mode is 'ai_recommended'
# ============================================================================
@pytest.mark.asyncio
async def test_default_mode_is_ai_recommended():
    user = await _create_test_user("Alice AI Default")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/api/fitness/nutrition-targets",
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nutrition_target_mode"] == "ai_recommended"
        assert data["active_source"] == "ai_recommended"
        assert data["active_targets"]["calories"] > 0
        assert data["active_targets"]["protein_g"] > 0
        assert data["active_targets"]["carbs_g"] > 0
        assert data["active_targets"]["fat_g"] > 0
        assert data["ai_recommended_targets"]["calories"] == data["active_targets"]["calories"]
        assert "disclaimer" in data
        assert "estimates for fitness planning" in data["disclaimer"]


# ============================================================================
# 2 & 3. Custom mode saves successfully and persists in database
# ============================================================================
@pytest.mark.asyncio
async def test_custom_mode_saves_and_persists():
    user = await _create_test_user("Bob Custom")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "nutrition_target_mode": "custom",
            "custom_calorie_target": 2450,
            "custom_protein_g": 190,
            "custom_carbs_g": 250,
            "custom_fat_g": 75,
        }
        res = await client.put(
            "/api/fitness/nutrition-targets",
            json=payload,
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nutrition_target_mode"] == "custom"
        assert data["active_source"] == "custom"
        assert data["active_targets"]["calories"] == 2450
        assert data["active_targets"]["protein_g"] == 190
        assert data["active_targets"]["carbs_g"] == 250
        assert data["active_targets"]["fat_g"] == 75
        assert data["custom_targets"]["calories"] == 2450

        # Verify DB persistence directly
        profile_in_db = await get_profile(user["id"])
        assert profile_in_db["nutrition_target_mode"] == "custom"
        assert profile_in_db["custom_calorie_target"] == 2450
        assert profile_in_db["custom_protein_g"] == 190
        assert profile_in_db["custom_carbs_g"] == 250
        assert profile_in_db["custom_fat_g"] == 75


# ============================================================================
# 4. Custom targets become active targets across /api/fitness and /api/profile
# ============================================================================
@pytest.mark.asyncio
async def test_custom_targets_become_active_targets():
    user = await _create_test_user("Charlie Active")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Set custom targets
        await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2600,
                "custom_protein_g": 180,
                "custom_carbs_g": 300,
                "custom_fat_g": 75,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )

        # GET /api/fitness
        fit_res = await client.get("/api/fitness", headers={"Authorization": f"Bearer {user['token']}"})
        assert fit_res.status_code == 200
        fit_data = fit_res.json()["fitness"]
        assert fit_data["calories"] == 2600
        assert fit_data["protein_g"] == 180
        assert fit_data["carbs_g"] == 300
        assert fit_data["fat_g"] == 75
        assert fit_data["active_source"] == "custom"
        assert fit_data["nutrition_target_mode"] == "custom"

        # GET /api/profile
        prof_res = await client.get("/api/profile", headers={"Authorization": f"Bearer {user['token']}"})
        assert prof_res.status_code == 200
        prof_data = prof_res.json()
        assert prof_data["fitness"]["calories"] == 2600
        assert prof_data["fitness"]["active_targets"]["calories"] == 2600
        assert prof_data["full_profile"]["fitness"]["nutrition_target_mode"] == "custom"
        assert prof_data["full_profile"]["fitness"]["custom_calorie_target"] == 2600


# ============================================================================
# 5. AI recommendation remains available in custom mode
# ============================================================================
@pytest.mark.asyncio
async def test_ai_recommendation_remains_available():
    user = await _create_test_user("Dave AI Available")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Set custom targets
        res = await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 3000,
                "custom_protein_g": 200,
                "custom_carbs_g": 350,
                "custom_fat_g": 90,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        data = res.json()
        assert data["active_targets"]["calories"] == 3000
        # AI recommended targets are still calculated and returned alongside
        assert "ai_recommended_targets" in data
        assert data["ai_recommended_targets"]["calories"] != 3000
        assert data["ai_recommended_targets"]["bmr"] > 0
        assert data["ai_recommended_targets"]["maintenance_calories"] > 0


# ============================================================================
# 6 & 8. AI recalculation endpoint and Keep My Custom Targets
# ============================================================================
@pytest.mark.asyncio
async def test_ai_recalculation_and_keep_custom():
    user = await _create_test_user("Eve Recalc")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Set custom targets first
        await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2200,
                "custom_protein_g": 160,
                "custom_carbs_g": 230,
                "custom_fat_g": 70,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )

        # Call POST /api/fitness/nutrition-targets/recalculate
        recalc_res = await client.post(
            "/api/fitness/nutrition-targets/recalculate",
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert recalc_res.status_code == 200
        recalc_data = recalc_res.json()
        assert "ai_recommended_targets" in recalc_data
        assert recalc_data["nutrition_target_mode"] == "custom"
        assert recalc_data["current_active_targets"]["calories"] == 2200

        # Verify custom targets remained active and intact
        get_res = await client.get("/api/fitness/nutrition-targets", headers={"Authorization": f"Bearer {user['token']}"})
        target_data = get_res.json()
        assert target_data["nutrition_target_mode"] == "custom"
        assert target_data["active_targets"]["calories"] == 2200
        assert target_data["custom_targets"]["calories"] == 2200


# ============================================================================
# 7. Switch to AI Recommended mode
# ============================================================================
@pytest.mark.asyncio
async def test_switch_to_ai_mode():
    user = await _create_test_user("Frank Switch")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Save custom targets
        await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2500,
                "custom_protein_g": 180,
                "custom_carbs_g": 280,
                "custom_fat_g": 75,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )

        # Switch mode to ai_recommended
        res = await client.put(
            "/api/fitness/nutrition-targets",
            json={"nutrition_target_mode": "ai_recommended"},
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["nutrition_target_mode"] == "ai_recommended"
        assert data["active_source"] == "ai_recommended"
        assert data["active_targets"]["calories"] == data["ai_recommended_targets"]["calories"]
        # Custom numbers are still preserved in custom_targets for quick reactivation
        assert data["custom_targets"]["calories"] == 2500


# ============================================================================
# 9 & 10. Weight logging: preserves custom targets, updates AI recommendations
# ============================================================================
@pytest.mark.asyncio
async def test_weight_logging_preserves_custom_and_updates_ai():
    user = await _create_test_user("Grace WeightLog", weight_kg=80.0)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Set custom targets
        await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2300,
                "custom_protein_g": 170,
                "custom_carbs_g": 240,
                "custom_fat_g": 70,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )

        initial_targets = (await client.get("/api/fitness/nutrition-targets", headers={"Authorization": f"Bearer {user['token']}"})).json()
        initial_ai_calories = initial_targets["ai_recommended_targets"]["calories"]

        # Log new weight (down to 72 kg)
        weight_res = await client.post(
            "/api/weight-logs",
            json={"weight_kg": 72.0},
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert weight_res.status_code == 200

        # Check targets after weight change
        updated_targets = (await client.get("/api/fitness/nutrition-targets", headers={"Authorization": f"Bearer {user['token']}"})).json()

        # 1. Custom targets remain completely untouched and active
        assert updated_targets["nutrition_target_mode"] == "custom"
        assert updated_targets["active_targets"]["calories"] == 2300
        assert updated_targets["custom_targets"]["calories"] == 2300

        # 2. AI recommended targets dynamically adjusted for the lower weight
        new_ai_calories = updated_targets["ai_recommended_targets"]["calories"]
        assert new_ai_calories != initial_ai_calories
        assert new_ai_calories < initial_ai_calories  # Lower weight -> lower maintenance/calories


# ============================================================================
# 11, 12, 13. Macro consistency math and warning banner
# ============================================================================
@pytest.mark.asyncio
async def test_macro_consistency_math_and_warnings():
    user = await _create_test_user("Heidi Macros")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Case 1: Consistent macros
        # Protein 150g (600 kcal) + Carbs 250g (1000 kcal) + Fat 60g (540 kcal) = 2140 kcal
        # Calorie Target: 2150 (diff: 10 kcal <= 150) -> NO warning
        res_ok = await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2150,
                "custom_protein_g": 150,
                "custom_carbs_g": 250,
                "custom_fat_g": 60,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        data_ok = res_ok.json()
        assert data_ok["macro_calories"] == 2140
        assert data_ok["macro_difference"] == 10
        assert data_ok["has_macro_warning"] is False
        assert data_ok["macro_warning_message"] is None

        # Case 2: Significant macro mismatch
        # Protein 100g (400 kcal) + Carbs 100g (400 kcal) + Fat 40g (360 kcal) = 1160 kcal
        # Calorie Target: 2500 (diff: 1340 kcal > 150) -> HAS warning
        res_warn = await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2500,
                "custom_protein_g": 100,
                "custom_carbs_g": 100,
                "custom_fat_g": 40,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        data_warn = res_warn.json()
        assert data_warn["macro_calories"] == 1160
        assert data_warn["macro_difference"] == 1340
        assert data_warn["has_macro_warning"] is True
        assert data_warn["macro_warning_message"] is not None
        assert "1,160" in data_warn["macro_warning_message"]
        assert "2,500" in data_warn["macro_warning_message"]


# ============================================================================
# 14. Validation bounds rejection (422)
# ============================================================================
@pytest.mark.asyncio
async def test_validation_bounds_rejected():
    user = await _create_test_user("Ivan Validation")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Calorie target too low (<1000)
        res_low = await client.put(
            "/api/fitness/nutrition-targets",
            json={"nutrition_target_mode": "custom", "custom_calorie_target": 500},
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert res_low.status_code == 422

        # Calorie target too high (>6000)
        res_high = await client.put(
            "/api/fitness/nutrition-targets",
            json={"nutrition_target_mode": "custom", "custom_calorie_target": 8000},
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert res_high.status_code == 422

        # Negative protein (<0)
        res_neg = await client.put(
            "/api/fitness/nutrition-targets",
            json={"nutrition_target_mode": "custom", "custom_protein_g": -10},
            headers={"Authorization": f"Bearer {user['token']}"},
        )
        assert res_neg.status_code == 422


# ============================================================================
# 15. Unauthorized access rejected (401)
# ============================================================================
@pytest.mark.asyncio
async def test_unauthorized_nutrition_targets():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res_get = await client.get("/api/fitness/nutrition-targets")
        assert res_get.status_code == 401

        res_put = await client.put("/api/fitness/nutrition-targets", json={"nutrition_target_mode": "custom"})
        assert res_put.status_code == 401

        res_recalc = await client.post("/api/fitness/nutrition-targets/recalculate")
        assert res_recalc.status_code == 401


# ============================================================================
# 16. Strict JWT Isolation
# ============================================================================
@pytest.mark.asyncio
async def test_strict_jwt_isolation():
    user_a = await _create_test_user("User A", weight_kg=70.0)
    user_b = await _create_test_user("User B", weight_kg=90.0)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # User A sets custom target 2100
        await client.put(
            "/api/fitness/nutrition-targets",
            json={"nutrition_target_mode": "custom", "custom_calorie_target": 2100},
            headers={"Authorization": f"Bearer {user_a['token']}"},
        )

        # User B sets custom target 3200
        await client.put(
            "/api/fitness/nutrition-targets",
            json={"nutrition_target_mode": "custom", "custom_calorie_target": 3200},
            headers={"Authorization": f"Bearer {user_b['token']}"},
        )

        # Fetch User A's targets with User A's token
        res_a = await client.get("/api/fitness/nutrition-targets", headers={"Authorization": f"Bearer {user_a['token']}"})
        assert res_a.json()["active_targets"]["calories"] == 2100

        # Fetch User B's targets with User B's token
        res_b = await client.get("/api/fitness/nutrition-targets", headers={"Authorization": f"Bearer {user_b['token']}"})
        assert res_b.json()["active_targets"]["calories"] == 3200


# ============================================================================
# 17. Gemini Context Respects Custom Targets
# ============================================================================
@pytest.mark.asyncio
async def test_gemini_context_respects_custom_targets():
    user = await _create_test_user("Kira Context", weight_kg=75.0)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await client.put(
            "/api/fitness/nutrition-targets",
            json={
                "nutrition_target_mode": "custom",
                "custom_calorie_target": 2750,
                "custom_protein_g": 210,
                "custom_carbs_g": 300,
                "custom_fat_g": 80,
            },
            headers={"Authorization": f"Bearer {user['token']}"},
        )

        ctx = await build_personalization_context(user["id"], domain="fitness", db=db)
        assert ctx["nutrition_target_mode"] == "custom"
        assert ctx["active_nutrition_targets"]["calories"] == 2750
        assert "user_constraints" in ctx
        assert any("Do NOT overwrite or contradict these user custom targets" in c for c in ctx["user_constraints"])
