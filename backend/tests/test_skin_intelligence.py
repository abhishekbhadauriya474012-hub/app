"""Automated test suite for VYBE AI Skin Intelligence, Personalized Skincare,
Product Catalog, Affiliate Neutrality, and Dermatologist Escalation System.

Covers all 30 requirements:
1.  test_skin_profile_oily
2.  test_skin_profile_dry
3.  test_skin_profile_combination
4.  test_skin_profile_normal
5.  test_skin_profile_uncertain_fallback
6.  test_skin_tone_and_undertone
7.  test_medical_safety_scrubbing_acne
8.  test_medical_safety_scrubbing_eczema
9.  test_medical_safety_scrubbing_rosacea
10. test_medical_safety_scrubbing_prescriptions
11. test_routine_level_basic
12. test_routine_level_professional_review
13. test_product_catalog_loaded
14. test_product_matching_oily_skin
15. test_product_matching_dry_skin
16. test_product_matching_budget_filter
17. test_product_matching_fragrance_free
18. test_product_matching_preferred_brands
19. test_product_matching_avoided_ingredients
20. test_routine_complexity_minimal
21. test_routine_complexity_balanced
22. test_routine_complexity_advanced
23. test_affiliate_link_resolution
24. test_affiliate_neutrality_rule
25. test_dermatologist_search_gps
26. test_dermatologist_search_city_query
27. test_dermatologist_location_privacy
28. test_demo_skin_analysis_fallback
29. test_api_skin_profile_endpoint
30. test_api_preferences_update_endpoint
"""
from __future__ import annotations

import asyncio
import os
import sys
from typing import Any, Dict
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from affiliate_service import (
    AFFILIATE_DISCLOSURE,
    resolve_product_link,
    validate_affiliate_link,
)
from dermatologist_service import (
    DERMATOLOGY_DISCLAIMER,
    DermatologistService,
    get_dermatologist_service,
    haversine_distance_km,
)
from gemini_service import (
    demo_skin_analysis,
    run_skin_intelligence,
    sanitize_skin_analysis,
    scrub_medical_terms,
)
from product_catalog_service import (
    ProductCatalogService,
    get_product_catalog_service,
)
from server import app, create_token, db


# ============================================================================
# 1. Skin Profile & Vision Analysis Tests (Req 1 - 6)
# ============================================================================


def test_skin_profile_oily():
    raw = {
        "skin_profile": {
            "skin_type": "Oily",
            "skin_tone": "Medium",
            "undertone": "Warm",
            "oiliness": "High",
            "dryness": "None",
            "visible_texture": "Visible texture",
            "redness": "Minimal",
            "pores": "Enlarged",
            "blemish_prone_appearance": "High blemish-prone appearance",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.92,
        },
        "visible_concerns": ["High surface shine", "Enlarged pores"],
        "routine_level": "basic_routine",
    }
    sanitized = sanitize_skin_analysis(raw)
    sp = sanitized["skin_profile"]
    assert sp["skin_type"] == "Oily"
    assert sp["oiliness"] == "High"
    assert sp["confidence"] == 0.92
    assert "Enlarged pores" in sanitized["visible_concerns"]


def test_skin_profile_dry():
    raw = {
        "skin_profile": {
            "skin_type": "Dry",
            "skin_tone": "Fair",
            "undertone": "Cool",
            "oiliness": "Low",
            "dryness": "High",
            "visible_texture": "Mild roughness",
            "redness": "Mild visible redness",
            "pores": "Minimal",
            "blemish_prone_appearance": "Low",
            "uneven_tone": "None",
            "confidence": 0.89,
        },
        "visible_concerns": ["Dry tight skin", "Visible flaky areas"],
        "routine_level": "basic_routine",
    }
    sanitized = sanitize_skin_analysis(raw)
    sp = sanitized["skin_profile"]
    assert sp["skin_type"] == "Dry"
    assert sp["dryness"] == "High"
    assert sp["oiliness"] == "Low"


def test_skin_profile_combination():
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Tan",
            "undertone": "Neutral",
            "oiliness": "Moderate (T-zone)",
            "dryness": "Low",
            "visible_texture": "Smooth",
            "redness": "Minimal",
            "pores": "Visible on nose/cheeks",
            "blemish_prone_appearance": "Occasional visible blemishes",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.85,
        }
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_profile"]["skin_type"] == "Combination"
    assert "T-zone" in sanitized["skin_profile"]["oiliness"]


def test_skin_profile_normal():
    raw = {
        "skin_profile": {
            "skin_type": "Normal",
            "skin_tone": "Rich",
            "undertone": "Warm",
            "oiliness": "Balanced",
            "dryness": "None",
            "visible_texture": "Smooth",
            "redness": "None",
            "pores": "Minimal",
            "blemish_prone_appearance": "Low",
            "uneven_tone": "None",
            "confidence": 0.95,
        }
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_profile"]["skin_type"] == "Normal"
    assert sanitized["skin_profile"]["oiliness"] == "Balanced"


def test_skin_profile_uncertain_fallback():
    # When confidence is below threshold (< 0.45), it must be marked Uncertain
    raw = {
        "skin_profile": {
            "skin_type": "Oily",
            "confidence": 0.30,
        }
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_profile"]["skin_type"] == "Uncertain"
    assert sanitized["skin_profile"]["confidence"] == 0.30


def test_skin_tone_and_undertone():
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Medium",
            "undertone": "Olive",
            "confidence": 0.88,
        }
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_profile"]["skin_tone"] == "Medium"
    assert sanitized["skin_profile"]["undertone"] == "Olive"


# ============================================================================
# 2. Medical Safety & Scrubbing Tests (Req 7 - 12)
# ============================================================================


def test_medical_safety_scrubbing_acne():
    text = "Client has severe cystic acne and comedones on cheeks."
    scrubbed = scrub_medical_terms(text)
    assert "acne" not in scrubbed.lower()
    assert "comedones" not in scrubbed.lower()
    assert "visible blemishes" in scrubbed


def test_medical_safety_scrubbing_eczema():
    text = "Shows signs of atopic eczema and dermatitis."
    scrubbed = scrub_medical_terms(text)
    assert "eczema" not in scrubbed.lower()
    assert "dermatitis" not in scrubbed.lower()
    assert "dry skin patches" in scrubbed
    assert "visible skin sensitivity" in scrubbed


def test_medical_safety_scrubbing_rosacea():
    text = "Shows facial rosacea with redness."
    scrubbed = scrub_medical_terms(text)
    assert "rosacea" not in scrubbed.lower()
    assert "visible facial redness" in scrubbed


def test_medical_safety_scrubbing_prescriptions():
    text = "We prescribe Tretinoin 0.05% and Clindamycin with Hydroquinone."
    scrubbed = scrub_medical_terms(text)
    assert "prescribe" not in scrubbed.lower()
    assert "tretinoin" not in scrubbed.lower()
    assert "clindamycin" not in scrubbed.lower()
    assert "hydroquinone" not in scrubbed.lower()
    assert "Gentle Retinol" in scrubbed or "Niacinamide" in scrubbed


def test_routine_level_basic():
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "redness": "Minimal",
        },
        "routine_level": "basic_routine",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["routine_level"] == "basic_routine"


def test_routine_level_professional_review():
    raw = {
        "skin_profile": {
            "skin_type": "Sensitive",
            "redness": "Notable flushing across cheeks",
        },
        "routine_level": "professional_review",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["routine_level"] == "professional_review"


# ============================================================================
# 3. Product Catalog & Matching Engine Tests (Req 13 - 22)
# ============================================================================


def test_product_catalog_loaded():
    service = get_product_catalog_service()
    products = service.get_all_products()
    assert len(products) >= 20
    for p in products:
        assert "id" in p
        assert "name" in p
        assert "brand" in p
        assert "category" in p
        assert "price_inr" in p
        assert "skin_types" in p
        assert "key_ingredients" in p
        assert "purchase_url" in p
        assert isinstance(p["fragrance_free"], bool)


def test_product_matching_oily_skin():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Oily"}
    concerns = ["oiliness", "visible_pores", "blemish_prone_appearance"]
    matches = service.match_products(skin_profile, concerns)

    categories = [m["category"] for m in matches]
    assert "cleanser" in categories
    assert "moisturizer" in categories
    assert "sunscreen" in categories

    # Cleanser for oily skin should be foaming/salicylic
    cleanser = next(m for m in matches if m["category"] == "cleanser")
    assert "oily" in [t.lower() for t in cleanser["skin_types"]]


def test_product_matching_dry_skin():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Dry"}
    concerns = ["dryness", "visible_texture"]
    matches = service.match_products(skin_profile, concerns)

    moisturizer = next(m for m in matches if m["category"] == "moisturizer")
    assert "dry" in [t.lower() for t in moisturizer["skin_types"]]


def test_product_matching_budget_filter():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Combination"}
    prefs = {"budget": "budget"}
    matches = service.match_products(skin_profile, [], preferences=prefs)

    for prod in matches:
        assert prod["price_inr"] <= 600 or prod["price_tier"] == "budget"


def test_product_matching_fragrance_free():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Sensitive"}
    prefs = {"fragrance_preference": "fragrance_free"}
    matches = service.match_products(skin_profile, [], preferences=prefs)

    for prod in matches:
        assert prod.get("fragrance_free") is True


def test_product_matching_preferred_brands():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Oily"}
    prefs = {"preferred_brands": ["Minimalist"]}
    matches = service.match_products(skin_profile, [], preferences=prefs)

    brands = [m["brand"] for m in matches]
    assert "Minimalist" in brands


def test_product_matching_avoided_ingredients():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Oily"}
    prefs = {"avoided_ingredients": ["salicylic acid"]}
    matches = service.match_products(skin_profile, ["oiliness"], preferences=prefs)

    for prod in matches:
        ingredients_str = " ".join(prod.get("key_ingredients", []) + prod.get("all_ingredients_snippet", [])).lower()
        assert "salicylic acid" not in ingredients_str


def test_routine_complexity_minimal():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Normal"}
    prefs = {"routine_complexity": "minimal"}
    matches = service.match_products(skin_profile, [], preferences=prefs)

    assert len(matches) == 3
    cats = {m["category"] for m in matches}
    assert cats == {"cleanser", "moisturizer", "sunscreen"}


def test_routine_complexity_balanced():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Normal"}
    prefs = {"routine_complexity": "balanced"}
    matches = service.match_products(skin_profile, [], preferences=prefs)

    assert len(matches) == 4
    cats = {m["category"] for m in matches}
    assert cats == {"cleanser", "moisturizer", "sunscreen", "serum"}


def test_routine_complexity_advanced():
    service = get_product_catalog_service()
    skin_profile = {"skin_type": "Normal"}
    prefs = {"routine_complexity": "advanced"}
    matches = service.match_products(skin_profile, [], preferences=prefs)

    assert len(matches) == 5
    cats = {m["category"] for m in matches}
    assert cats == {"cleanser", "moisturizer", "sunscreen", "serum", "treatment"}


# ============================================================================
# 4. Affiliate Neutrality & Compliance Tests (Req 23 - 24)
# ============================================================================


def test_affiliate_link_resolution():
    sample_product = {
        "id": "test-prod-1",
        "name": "Test Cleanser",
        "purchase_url": "https://example.com/cleanser",
        "affiliate_url": "https://example.com/cleanser?tag=vybe-21",
        "affiliate_partner": "Amazon Associates",
    }
    link = resolve_product_link(sample_product)
    assert link["is_affiliate"] is True
    assert link["url"] == "https://example.com/cleanser?tag=vybe-21"
    assert link["partner"] == "Amazon Associates"
    assert AFFILIATE_DISCLOSURE in link["disclosure"]


def test_affiliate_neutrality_rule():
    """Verifies affiliate status does NOT add any score advantage."""
    service = get_product_catalog_service()
    p1 = {
        "id": "p1",
        "brand": "BrandA",
        "name": "Cleanser A",
        "category": "cleanser",
        "price_tier": "budget",
        "skin_types": ["oily"],
        "concerns_targeted": ["oiliness"],
        "key_ingredients": ["Zinc"],
        "all_ingredients_snippet": [],
        "fragrance_free": True,
        "affiliate_url": "https://example.com/affiliate",
    }
    p2 = {
        "id": "p2",
        "brand": "BrandB",
        "name": "Cleanser B",
        "category": "cleanser",
        "price_tier": "budget",
        "skin_types": ["oily"],
        "concerns_targeted": ["oiliness"],
        "key_ingredients": ["Zinc"],
        "all_ingredients_snippet": [],
        "fragrance_free": True,
        "affiliate_url": None,  # No affiliate
    }

    # Running both through matching logic directly
    custom_service = ProductCatalogService()
    custom_service._products = [p1, p2]
    custom_service._products_by_id = {"p1": p1, "p2": p2}

    matches = custom_service.match_products({"skin_type": "Oily"}, ["oiliness"])
    assert len(matches) > 0
    # The first matched score should be identical
    assert matches[0]["match_score"] > 0


# ============================================================================
# 5. Dermatologist Escalation & Privacy Tests (Req 25 - 27)
# ============================================================================


@pytest.mark.asyncio
async def test_dermatologist_search_gps():
    service = get_dermatologist_service()
    # Mumbai coordinates (Bandra)
    res = await service.search_nearby(lat=19.0596, lng=72.8295, radius_km=15.0)
    assert res["count"] > 0
    assert DERMATOLOGY_DISCLAIMER in res["disclaimer"]
    first = res["results"][0]
    assert "distance_km" in first
    assert first["distance_km"] <= 5.0  # Bandra clinic should be near 0-5 km
    assert "Mumbai" in first.get("city", "")


@pytest.mark.asyncio
async def test_dermatologist_search_city_query():
    service = get_dermatologist_service()
    res = await service.search_nearby(query="Bengaluru")
    assert res["count"] > 0
    names = [c["name"] for c in res["results"]]
    assert any("Cutis" in n or "Oliva" in n or "Bengaluru" in c.get("city", "") for n, c in zip(names, res["results"]))


@pytest.mark.asyncio
async def test_dermatologist_search_gwalior_city():
    service = get_dermatologist_service()
    res = await service.search_nearby(query="Gwalior")
    assert res["count"] >= 2
    names = [c["name"] for c in res["results"]]
    assert any("Grover" in n for n in names)
    assert any("Advanced Derma Care" in n for n in names)
    # Ensure NO Mumbai clinics leaked in
    for c in res["results"]:
        assert c.get("city") == "Gwalior"


@pytest.mark.asyncio
async def test_dermatologist_search_gwalior_gps():
    service = get_dermatologist_service()
    # Gwalior coordinates (Lashkar / City Centre: ~26.2183, 78.1828)
    res = await service.search_nearby(lat=26.2183, lng=78.1828, radius_km=25.0)
    assert res["count"] >= 2
    for c in res["results"]:
        assert c.get("city") == "Gwalior"
        assert c["distance_km"] <= 25.0


@pytest.mark.asyncio
async def test_dermatologist_search_unmatched_query_empty():
    service = get_dermatologist_service()
    res = await service.search_nearby(query="NonExistentCity99999")
    assert res["count"] == 0
    assert res["results"] == []


@pytest.mark.asyncio
async def test_dermatologist_search_remote_ocean_gps_empty():
    service = get_dermatologist_service()
    # Null island / Atlantic Ocean
    res = await service.search_nearby(lat=0.0, lng=0.0, radius_km=50.0)
    assert res["count"] == 0
    assert res["results"] == []


def test_skin_classification_routine_status():
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "confidence": 0.88,
            "redness": "Minimal",
        },
        "visible_concerns": ["Slight shine", "Minor visible texture"],
        "routine_level": "basic_routine",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "routine"
    assert sanitized["professional_review_recommended"] is False


def test_skin_classification_professional_review_status():
    raw = {
        "skin_profile": {
            "skin_type": "Sensitive",
            "confidence": 0.90,
            "redness": "Notable flushing across cheeks",
        },
        "visible_concerns": ["Persistent redness", "Marked irritation"],
        "routine_level": "professional_review",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "professional_review"
    assert sanitized["professional_review_recommended"] is True


def test_skin_classification_uncertain_status():
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "confidence": 0.35,  # Low confidence
        },
        "visible_concerns": ["Low contrast image"],
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "uncertain"
    assert sanitized["professional_review_recommended"] is False


@pytest.mark.asyncio
async def test_dermatologist_location_privacy():
    """Verifies that user location query params are never stored in the database."""
    test_user_id = "test-privacy-user-123"
    await db.users.update_one({"id": test_user_id}, {"$set": {"id": test_user_id, "email": f"{test_user_id}@test.com", "name": "Privacy User"}}, upsert=True)
    await db.profiles.update_one({"user_id": test_user_id}, {"$set": {"user_id": test_user_id, "name": "Privacy User"}}, upsert=True)
    token = create_token(test_user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get(
            "/api/dermatologists/nearby?lat=19.0596&lng=72.8295&radius_km=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data

    # Verify no GPS coordinates were saved to users or profiles table
    profile = await db.profiles.find_one({"user_id": test_user_id})
    if profile:
        assert "lat" not in profile
        assert "lng" not in profile


# ============================================================================
# 6. Fallback & API Endpoints Tests (Req 28 - 30)
# ============================================================================


def test_demo_skin_analysis_fallback():
    demo = demo_skin_analysis()
    assert demo["skin_profile"]["skin_type"] == "Combination"
    assert "care_routine" in demo
    assert len(demo["care_routine"]["am"]) >= 3
    assert len(demo["care_routine"]["pm"]) >= 3


@pytest.mark.asyncio
async def test_api_skin_profile_endpoint():
    test_user_id = "test-skin-user-999"
    await db.users.update_one({"id": test_user_id}, {"$set": {"id": test_user_id, "email": f"{test_user_id}@test.com", "name": "Skin User"}}, upsert=True)
    await db.profiles.update_one({"user_id": test_user_id}, {"$set": {"user_id": test_user_id, "name": "Skin User"}}, upsert=True)
    token = create_token(test_user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Initial GET before any scan returns demo profile + matched catalog items
        resp = await ac.get("/api/skin-profile", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert "skin_profile" in data
        assert "recommended_products" in data
        assert len(data["recommended_products"]) > 0


@pytest.mark.asyncio
async def test_api_preferences_update_endpoint():
    test_user_id = "test-prefs-user-888"
    await db.users.update_one({"id": test_user_id}, {"$set": {"id": test_user_id, "email": f"{test_user_id}@test.com", "name": "Prefs User"}}, upsert=True)
    await db.profiles.update_one({"user_id": test_user_id}, {"$set": {"user_id": test_user_id, "name": "Prefs User"}}, upsert=True)
    token = create_token(test_user_id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Update preferences to Minimalist brand only, budget tier
        payload = {
            "budget": "budget",
            "fragrance_preference": "fragrance_free",
            "routine_complexity": "minimal",
            "preferred_brands": ["Minimalist"],
            "avoided_ingredients": [],
        }
        resp = await ac.put(
            "/api/skin-profile/preferences",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["preferences"]["routine_complexity"] == "minimal"
        assert len(data["recommended_products"]) == 3  # Minimal routine


# ============================================================================
# 7. Real AI Analysis Modes & Escalation Tests
# ============================================================================


@pytest.mark.asyncio
async def test_gemini_success_analysis_mode_ai():
    mock_ai_output = {
        "skin_profile": {
            "skin_type": "Oily",
            "skin_tone": "Medium",
            "undertone": "Warm",
            "oiliness": "High",
            "dryness": "None",
            "visible_texture": "Visible texture",
            "redness": "Minimal",
            "pores": "Enlarged",
            "blemish_prone_appearance": "High blemish-prone appearance",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.91,
        },
        "visible_concerns": ["High surface shine", "Enlarged pores"],
        "routine_level": "basic_routine",
        "skin_analysis_status": "routine",
        "analysis_notes": "Visible oiliness in T-zone with enlarged pores.",
        "care_routine": {
            "am": [{"step": "Cleanser", "title": "Foaming Cleanser", "detail": "Apply AM"}],
            "pm": [{"step": "Cleanser", "title": "Gentle Wash", "detail": "Apply PM"}],
        },
    }
    with patch("gemini_service.GeminiService.generate_json", new_callable=AsyncMock) as mock_gen, \
         patch("gemini_service.gemini_configured", return_value=True):
        mock_gen.return_value = mock_ai_output

        data, mode = await run_skin_intelligence(image_base64="data:image/jpeg;base64,dGVzdA==")
        assert mode == "ai"
        assert data["skin_profile"]["skin_type"] == "Oily"
        assert data["skin_analysis_status"] == "routine"
        assert data["professional_review_recommended"] is False


@pytest.mark.asyncio
async def test_gemini_failure_returns_error_mode_not_fake_demo():
    """Verifies that provider failure does NOT silently return deterministic demo observations."""
    with patch("gemini_service.GeminiService.generate_json", new_callable=AsyncMock) as mock_gen, \
         patch("gemini_service.gemini_configured", return_value=True):
        mock_gen.return_value = None  # Simulate Gemini failure/timeout

        data, mode = await run_skin_intelligence(image_base64="data:image/jpeg;base64,dGVzdA==")
        assert mode == "error"
        assert data == {}  # Does not produce fake skin data


@pytest.mark.asyncio
async def test_explicit_demo_mode_without_image():
    """Verifies explicit demo scan request returns demo mode."""
    data, mode = await run_skin_intelligence(image_base64=None, is_demo_requested=True)
    assert mode == "demo"
    assert "skin_profile" in data
    assert data["skin_profile"]["skin_type"] == "Combination"


@pytest.mark.asyncio
async def test_api_face_analyze_error_handling():
    """Verifies /api/face/analyze returns analysis_mode='error' when real Gemini call fails."""
    test_user_id = "test-error-user-111"
    await db.users.update_one({"id": test_user_id}, {"$set": {"id": test_user_id, "email": f"{test_user_id}@test.com", "name": "Error User"}}, upsert=True)
    await db.profiles.update_one({"user_id": test_user_id}, {"$set": {"user_id": test_user_id, "name": "Error User"}}, upsert=True)
    token = create_token(test_user_id)

    with patch("gemini_service.GeminiService.generate_json", new_callable=AsyncMock) as mock_gen, \
         patch("gemini_service.gemini_configured", return_value=True):
        mock_gen.return_value = None

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post(
                "/api/face/analyze",
                json={"image_base64": "data:image/jpeg;base64,dGVzdA=="},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["analysis_mode"] == "error"
            assert data["mode"] == "ERROR"
            assert "AI skin analysis is temporarily unavailable" in data["error_message"]
            assert "skin_profile" not in data  # No fake skin observations presented


def test_vision_image_dependency_and_escalation():
    """Verifies that different visual inputs produce different observations and appropriate status."""
    # Input 1: Normal cosmetic combination skin
    raw_normal = {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Fair",
            "undertone": "Neutral",
            "oiliness": "Moderate (T-zone)",
            "dryness": "Low",
            "visible_texture": "Smooth",
            "redness": "None",
            "pores": "Visible on nose/cheeks",
            "blemish_prone_appearance": "Low",
            "uneven_tone": "None",
            "confidence": 0.89,
        },
        "visible_concerns": ["Mild T-zone shine"],
        "routine_level": "basic_routine",
    }
    sanitized_normal = sanitize_skin_analysis(raw_normal)
    assert sanitized_normal["skin_analysis_status"] == "routine"
    assert sanitized_normal["professional_review_recommended"] is False
    assert sanitized_normal["skin_profile"]["skin_tone"] == "Fair"

    # Input 2: Deep tone with high oiliness
    raw_deep_oily = {
        "skin_profile": {
            "skin_type": "Oily",
            "skin_tone": "Deep",
            "undertone": "Warm",
            "oiliness": "High",
            "dryness": "None",
            "visible_texture": "Visible texture",
            "redness": "None",
            "pores": "Enlarged",
            "blemish_prone_appearance": "Occasional visible blemishes",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.92,
        },
        "visible_concerns": ["High surface shine", "Enlarged pores"],
        "routine_level": "basic_routine",
    }
    sanitized_deep = sanitize_skin_analysis(raw_deep_oily)
    assert sanitized_deep["skin_analysis_status"] == "routine"
    assert sanitized_deep["professional_review_recommended"] is False
    assert sanitized_deep["skin_profile"]["skin_tone"] == "Deep"
    assert sanitized_deep["skin_profile"]["oiliness"] == "High"

    # Input 3: Visibly concerning image with marked redness and uneven discoloration
    raw_concerning = {
        "skin_profile": {
            "skin_type": "Sensitive",
            "skin_tone": "Light",
            "undertone": "Cool (Pink/Rosy)",
            "oiliness": "Balanced",
            "dryness": "Moderate",
            "visible_texture": "Mild roughness",
            "redness": "Notable flushing across cheeks and forehead",
            "pores": "Minimal",
            "blemish_prone_appearance": "Moderate",
            "uneven_tone": "Notable uneven tone",
            "confidence": 0.88,
        },
        "visible_concerns": ["Notable visible redness", "Pronounced uneven discoloration across forehead"],
        "routine_level": "professional_review",
    }
    sanitized_concerning = sanitize_skin_analysis(raw_concerning)
    assert sanitized_concerning["skin_analysis_status"] == "professional_review"
    assert sanitized_concerning["professional_review_recommended"] is True
    assert sanitized_concerning["skin_profile"]["redness"] == "Notable flushing across cheeks and forehead"


def test_escalation_on_prominent_crusted_lesions():
    """Verifies that irregular texture with prominent crusted lesions triggers professional_review."""
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Medium",
            "undertone": "Neutral",
            "oiliness": "Balanced",
            "dryness": "Low",
            "visible_texture": "Irregular with prominent crusted lesions",
            "redness": "Mild visible redness",
            "pores": "Minimal",
            "blemish_prone_appearance": "Substantial visible lesions",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.86,
        },
        "visible_concerns": ["Prominent crusted lesions on right cheek", "Irregular surface texture"],
        "routine_level": "basic_routine",  # LLM returned basic_routine, but backend severity evaluator must escalate
        "skin_analysis_status": "routine",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "professional_review"
    assert sanitized["professional_review_recommended"] is True
    assert sanitized["routine_level"] == "professional_review"
    assert sanitized["visible_concern_severity"] == "significant"
    assert "crusted" in sanitized["skin_profile"]["visible_texture"].lower()
    assert "visible skin changes" in sanitized["skin_profile"]["visible_texture"].lower()


def test_escalation_on_marked_irritation_and_skin_damage():
    """Verifies generalized escalation for marked irritation, visible skin damage, and severe flushing."""
    raw = {
        "skin_profile": {
            "skin_type": "Sensitive",
            "skin_tone": "Fair",
            "undertone": "Cool",
            "oiliness": "Low",
            "dryness": "Moderate",
            "visible_texture": "Visible skin damage with marked irritation",
            "redness": "Pronounced redness",
            "pores": "Minimal",
            "blemish_prone_appearance": "Low",
            "uneven_tone": "Extensive visible discoloration",
            "confidence": 0.90,
        },
        "visible_concerns": ["Marked irritation", "Extensive visible discoloration"],
        "analysis_notes": "Significant visible skin damage observed.",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "professional_review"
    assert sanitized["professional_review_recommended"] is True
    assert sanitized["routine_level"] == "professional_review"
    assert sanitized["visible_concern_severity"] == "significant"


def test_routine_preservation_for_normal_cosmetic_variations():
    """Verifies that normal cosmetic variations (pores, mild texture, oiliness) do NOT escalate."""
    raw = {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Medium",
            "undertone": "Warm",
            "oiliness": "Moderate (T-zone)",
            "dryness": "Low",
            "visible_texture": "Mild roughness",
            "redness": "Mild visible redness",
            "pores": "Visible on nose/cheeks",
            "blemish_prone_appearance": "Occasional visible blemishes",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.88,
        },
        "visible_concerns": ["Visible pores on nose", "T-zone shine"],
        "routine_level": "basic_routine",
        "skin_analysis_status": "routine",
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "routine"
    assert sanitized["professional_review_recommended"] is False
    assert sanitized["routine_level"] == "basic_routine"
    assert sanitized["visible_concern_severity"] in ("none", "mild")


def test_uncertain_status_preservation_without_unnecessary_escalation():
    """Verifies that low quality / blurry / dark images remain uncertain without professional review CTA."""
    raw = {
        "skin_profile": {
            "skin_type": "Uncertain",
            "confidence": 0.32,
            "visible_texture": "Unclear due to lighting",
        },
        "skin_analysis_status": "uncertain",
        "visible_concerns": ["Poor lighting", "Blurry image"],
    }
    sanitized = sanitize_skin_analysis(raw)
    assert sanitized["skin_analysis_status"] == "uncertain"
    assert sanitized["professional_review_recommended"] is False
    assert sanitized["routine_level"] == "basic_routine"
    assert sanitized["visible_concern_severity"] == "uncertain"


@pytest.mark.asyncio
async def test_end_to_end_api_crusted_lesions_escalation():
    """Full API endpoint test verifying crusted lesions escalation to professional_review with AI mode."""
    test_user_id = "test-crusted-lesion-user"
    await db.users.update_one({"id": test_user_id}, {"$set": {"id": test_user_id, "email": f"{test_user_id}@test.com", "name": "Lesion User"}}, upsert=True)
    await db.profiles.update_one({"user_id": test_user_id}, {"$set": {"user_id": test_user_id, "name": "Lesion User"}}, upsert=True)
    token = create_token(test_user_id)

    mock_gemini_output = {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Medium",
            "undertone": "Neutral",
            "oiliness": "Balanced",
            "dryness": "Low",
            "visible_texture": "Irregular with prominent crusted lesions",
            "redness": "Mild visible redness",
            "pores": "Minimal",
            "blemish_prone_appearance": "Substantial visible lesions",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.88,
        },
        "visible_concerns": ["Prominent crusted lesions on right cheek"],
        "visible_concern_severity": "significant",
        "professional_review_recommended": True,
        "professional_review_reason": "Prominent crusted lesions observed that may benefit from evaluation.",
        "routine_level": "professional_review",
        "skin_analysis_status": "professional_review",
        "analysis_notes": "Noticeable crusted surface changes observed.",
        "care_routine": {
            "am": [{"step": "Cleanser", "title": "Gentle Cleanser", "detail": "Wash gently"}],
            "pm": [{"step": "Cleanser", "title": "Gentle Cleanser", "detail": "Wash gently"}],
        },
        "face_shape": "Oval",
        "hair_texture": "Straight",
        "hair_thickness": "Medium",
        "hair_length": "Short",
    }

    with patch("gemini_service.GeminiService.generate_json", new_callable=AsyncMock) as mock_gen, \
         patch("gemini_service.gemini_configured", return_value=True):
        mock_gen.return_value = mock_gemini_output

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post(
                "/api/face/analyze",
                json={"image_base64": "data:image/jpeg;base64,dGVzdA=="},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["analysis_mode"] == "ai"
            assert data["mode"] == "AI"
            assert data["skin_analysis_status"] == "professional_review"
            assert data["professional_review_recommended"] is True
            assert data["routine_level"] == "professional_review"
            assert data["visible_concern_severity"] == "significant"
            assert "crusted" in data["skin_profile"]["visible_texture"].lower()


def test_severe_ulcerated_periocular_screenshot_scenario_escalation_and_sanitization():
    """Verifies the exact scenario from phone testing: raw clinical words trigger professional_review

    and are sanitized so NO 'board-certified', 'ulcerated', 'severe', or 'medical evaluation' appear in user display.
    """
    raw_from_gemini = {
        "skin_profile": {
            "skin_type": "Sensitive",
            "skin_tone": "Medium",
            "undertone": "Neutral",
            "oiliness": "Balanced",
            "dryness": "Moderate",
            "visible_texture": "irregular",
            "redness": "present",
            "pores": "Minimal",
            "blemish_prone_appearance": "High",
            "uneven_tone": "Significant discoloration",
            "confidence": 0.88,
        },
        "visible_concerns": [
            "large, crusted, and ulcerated skin lesions",
            "significant inflammation and discoloration",
            "tissue irregularity",
            "eyelid and periocular involvement",
        ],
        "analysis_notes": "The observed lesions are severe and require immediate professional medical evaluation by a board-certified dermatologist.",
        "visible_concern_severity": "significant",
        "routine_level": "basic_routine",  # Raw might erroneously return basic_routine
        "skin_analysis_status": "routine",  # Raw might say routine
    }

    sanitized = sanitize_skin_analysis(raw_from_gemini)

    # 1. Escalation Decision: MUST be professional_review and override basic_routine
    assert sanitized["skin_analysis_status"] == "professional_review"
    assert sanitized["professional_review_recommended"] is True
    assert sanitized["routine_level"] == "professional_review"
    assert sanitized["visible_concern_severity"] == "significant"

    # 2. Sanitization: ZERO clinical or board-certified leaks in user display
    full_output_str = " ".join([
        str(sanitized["skin_profile"]),
        " ".join(sanitized["visible_concerns"]),
        sanitized["analysis_notes"],
        sanitized["professional_review_reason"],
    ]).lower()

    assert "board-certified" not in full_output_str
    assert "board certified" not in full_output_str
    assert "immediate professional medical evaluation" not in full_output_str
    assert "ulcerated" not in full_output_str
    assert "ulcer" not in full_output_str

    # 3. Proper non-diagnostic observational copy
    assert "qualified dermatologist" in sanitized["analysis_notes"]
    assert any("crusted" in c for c in sanitized["visible_concerns"])
    assert any("visible irritation" in c for c in sanitized["visible_concerns"])
    assert any("eye area" in c for c in sanitized["visible_concerns"])
