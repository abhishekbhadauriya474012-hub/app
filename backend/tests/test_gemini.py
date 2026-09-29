"""Automated test suite for Google Gemini AI integration in VYBE.

Tests:
- gemini_service configuration, initialization, and client loading.
- JSON extraction and robust parsing (markdown fences, raw JSON, nested coercion).
- Image base64 decoding and MIME type detection for multimodal vision.
- Async generation with mocked google-genai Client.
- Retry logic for timeouts and rate limits (429).
- Appearance analysis, Hairstyle personalization, and Fashion recommendation schemas.
- Safe DEMO MODE fallback on missing keys, provider errors, and quota exhaustion.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
from typing import Any, Dict, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from gemini_service import (
    GeminiService,
    decode_image_base64,
    detect_image_mime,
    extract_json,
    gemini_configured,
    get_gemini_service,
    run_gemini,
)
from server import (
    DEMO_PROFILE,
    FashionInput,
    HairstyleInput,
    appearance_demo,
    fashion_demo,
    normalize_fashion,
    run_ai,
    sanitize_appearance,
)


# ============================================================================
# 1. Configuration & Service Tests
# ============================================================================


def test_gemini_configured_flag():
    with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
        assert gemini_configured() is False

    with patch.dict(os.environ, {"GEMINI_API_KEY": "AIzaSyFakeKeyTest12345"}):
        assert gemini_configured() is True


def test_gemini_service_initialization():
    service = GeminiService(api_key="test_key", model="gemini-2.5-flash", timeout=15.0, max_retries=3)
    assert service._api_key == "test_key"
    assert service.model == "gemini-2.5-flash"
    assert service.timeout == 15.0
    assert service.max_retries == 3


def test_gemini_service_unconfigured_returns_none():
    with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
        service = GeminiService(api_key="")
        assert service._get_client() is None


# ============================================================================
# 2. JSON Extraction & Parsing Tests
# ============================================================================


def test_extract_json_standard():
    payload = {"face_shape": "Oval", "skin_type": "Combination"}
    raw = json.dumps(payload)
    assert extract_json(raw) == payload


def test_extract_json_markdown_fence():
    payload = {"style_match": "Streetwear", "top": "Oversized hoodie"}
    raw = f"Here is the recommended outfit:\n```json\n{json.dumps(payload)}\n```\nEnjoy!"
    assert extract_json(raw) == payload


def test_extract_json_raw_in_text():
    payload = {"suggestion": "Textured crop", "result": "Personalized Crop"}
    raw = f"Some preamble text {json.dumps(payload)} and some trailing notes."
    assert extract_json(raw) == payload


def test_extract_json_invalid():
    assert extract_json("") is None
    assert extract_json("This is not valid JSON at all.") is None


def test_extract_json_coerces_list_to_dict():
    payload = [{"face_shape": "Square", "skin_type": "Oily"}]
    raw = json.dumps(payload)
    assert extract_json(raw) == {"face_shape": "Square", "skin_type": "Oily"}


# ============================================================================
# 3. Multimodal Image Parsing & MIME Detection Tests
# ============================================================================


def test_detect_image_mime_png():
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    assert detect_image_mime(png_bytes) == "image/png"


def test_detect_image_mime_jpeg():
    jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF"
    assert detect_image_mime(jpeg_bytes) == "image/jpeg"


def test_detect_image_mime_webp():
    webp_bytes = b"RIFF\x00\x00\x00\x00WEBPVP8 "
    assert detect_image_mime(webp_bytes) == "image/webp"


def test_decode_image_base64_data_uri():
    sample_bytes = b"\x89PNG\r\n\x1a\nfakeimagecontent"
    encoded = base64.b64encode(sample_bytes).decode("utf-8")
    data_uri = f"data:image/png;base64,{encoded}"

    data, mime = decode_image_base64(data_uri)
    assert data == sample_bytes
    assert mime == "image/png"


def test_decode_image_base64_raw():
    sample_bytes = b"\xff\xd8\xff\xe0rawjpegcontent"
    encoded = base64.b64encode(sample_bytes).decode("utf-8")

    data, mime = decode_image_base64(encoded)
    assert data == sample_bytes
    assert mime == "image/jpeg"


# ============================================================================
# 4. Async Generation & Mocking Tests
# ============================================================================


@pytest.mark.asyncio
async def test_generate_json_success():
    expected_response = {
        "suggestion": "Modern Mullet",
        "preference": "Keep it stylish",
        "result": "Textured Modern Mullet",
        "explanation": "Balanced length and volume.",
    }

    mock_resp = MagicMock()
    mock_resp.text = json.dumps(expected_response)

    mock_generate = AsyncMock(return_value=mock_resp)

    service = GeminiService(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    result = await service.generate_json(prompt="Suggest hairstyle")
    assert result == expected_response
    assert mock_generate.call_count == 1


@pytest.mark.asyncio
async def test_generate_json_multimodal():
    expected_response = {
        "face_shape": "Oval",
        "skin_type": "Normal",
        "hair_texture": "Wavy",
        "hair_thickness": "Medium",
        "hair_length": "Medium",
        "visible_concerns": ["Slight dryness"],
        "care": [{"title": "Gentle Cleanser", "detail": "Wash daily"}],
    }

    mock_resp = MagicMock()
    mock_resp.text = json.dumps(expected_response)
    mock_generate = AsyncMock(return_value=mock_resp)

    service = GeminiService(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    sample_png = b"\x89PNG\r\n\x1a\nfakeimagebytes"
    img_b64 = f"data:image/png;base64,{base64.b64encode(sample_png).decode()}"

    result = await service.generate_json(prompt="Analyze portrait", image_base64=img_b64)
    assert result == expected_response
    assert mock_generate.call_count == 1


@pytest.mark.asyncio
async def test_generate_json_retry_on_rate_limit_429():
    expected_response = {"style_match": "Minimal", "top": "White Tee"}

    mock_resp = MagicMock()
    mock_resp.text = json.dumps(expected_response)

    # First call raises 429 rate limit exception, second call succeeds
    mock_generate = AsyncMock(side_effect=[Exception("429 Resource Exhausted / Quota Limit"), mock_resp])

    service = GeminiService(api_key="mock_key", max_retries=2)
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        result = await service.generate_json(prompt="Get fashion")
        assert result == expected_response
        assert mock_generate.call_count == 2
        assert mock_sleep.call_count == 1


@pytest.mark.asyncio
async def test_generate_json_timeout_fallback():
    # Times out on all retries
    mock_generate = AsyncMock(side_effect=asyncio.TimeoutError("Timeout"))

    service = GeminiService(api_key="mock_key", timeout=0.1, max_retries=2)
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    with patch("asyncio.sleep", new_callable=AsyncMock):
        result = await service.generate_json(prompt="Analyze")
        assert result is None
        assert mock_generate.call_count == 2


@pytest.mark.asyncio
async def test_generate_json_malformed_text_fallback():
    mock_resp = MagicMock()
    mock_resp.text = "I am an AI and cannot return JSON right now."
    mock_generate = AsyncMock(return_value=mock_resp)

    service = GeminiService(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    result = await service.generate_json(prompt="Give recommendation")
    assert result is None


# ============================================================================
# 5. Schema & Contract Preservation Tests
# ============================================================================


def test_sanitize_appearance_medical_term_scrubbing():
    raw_ai_data = {
        "face_shape": "Square",
        "skin_type": "Oily",
        "hair_texture": "Wavy",
        "hair_thickness": "Thick",
        "hair_length": "Short",
        "visible_concerns": ["Severe acne on forehead", "Eczema around cheeks"],
        "care": [{"title": "Salicylic Acid Cleanser", "detail": "Apply daily"}],
    }

    sanitized = sanitize_appearance(raw_ai_data, DEMO_PROFILE)

    assert sanitized["face_shape"] == "Square"
    assert sanitized["skin_type"] == "Oily"
    # Verify clinical terms are scrubbed safely to non-medical language
    assert "acne" not in str(sanitized["visible_concerns"]).lower()
    assert "eczema" not in str(sanitized["visible_concerns"]).lower()
    assert any("visible blemishes" in concern for concern in sanitized["visible_concerns"])


def test_sanitize_appearance_empty_fallback():
    sanitized = sanitize_appearance(None, DEMO_PROFILE)
    demo = appearance_demo(DEMO_PROFILE)
    assert sanitized["face_shape"] == demo["face_shape"]
    assert sanitized["skin_type"] == demo["skin_type"]
    assert len(sanitized["care"]) == 3


def test_normalize_fashion_structure():
    payload = FashionInput(styles=["Oversized", "Streetwear"], style_note="Prefer dark tones", occasion="Casual")
    raw_ai_fashion = {
        "style_match": "Dark Oversized Streetwear",
        "occasion": "Casual",
        "top": "Heavyweight black tee",
        "bottom": "Dark grey cargo pants",
        "shoes": "Black skate shoes",
        "accessories": "Matte silver chain",
        "colors": "Obsidian, charcoal, muted grey",
        "fit": "Boxy, relaxed drop-shoulder",
        "signals": {"fit": "Optimal", "color": "High Match", "proportion": "Balanced", "style_match": "95%"},
        "explanation": "Structured silhouette highlighting dark streetwear aesthetics.",
    }

    normalized = normalize_fashion(raw_ai_fashion, payload, DEMO_PROFILE)

    assert normalized["style_match"] == "Dark Oversized Streetwear"
    assert normalized["top"] == "Heavyweight black tee"
    assert normalized["bottom"] == "Dark grey cargo pants"
    assert "fit" in normalized["signals"]
    assert "color" in normalized["signals"]


def test_fashion_demo_fallback():
    payload = FashionInput(styles=["Minimal"], style_note="", occasion="Work")
    demo = fashion_demo(payload, DEMO_PROFILE)
    assert demo["occasion"] == "Work"
    assert "top" in demo
    assert "bottom" in demo
    assert "signals" in demo


@pytest.mark.asyncio
async def test_run_ai_seamless_demo_fallback_when_unconfigured():
    with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
        res = await run_ai("Test prompt")
        assert res is None


# ============================================================================
# 6. Endpoint Unit & Handler Tests
# ============================================================================


@pytest.mark.asyncio
async def test_analyze_appearance_endpoint_ai_success():
    from server import AppearanceInput, analyze_appearance

    mock_ai_output = {
        "skin_profile": {
            "skin_type": "Normal",
            "skin_tone": "Medium",
            "undertone": "Warm",
            "visible_texture": "Smooth",
            "redness": "None",
            "pores": "Minimal",
            "blemish_prone_appearance": "Low",
            "uneven_tone": "None",
            "confidence": 0.90,
        },
        "visible_concerns": ["Light shine"],
        "routine_level": "basic_routine",
        "skin_analysis_status": "routine",
        "professional_review_recommended": False,
        "analysis_notes": "Healthy skin barrier with minimal texture.",
        "care_routine": {
            "am": [{"step": "Cleanser", "title": "Gentle Cleanser", "detail": "Every morning"}],
            "pm": [{"step": "Cleanser", "title": "Gentle Cleanser", "detail": "Every evening"}],
        },
        "face_shape": "Oval",
        "hair_texture": "Wavy",
        "hair_thickness": "Medium",
        "hair_length": "Medium",
    }

    dummy_user = {"id": "user-123", "email": "test@vybe.app", "name": "Test User"}
    mock_db = MagicMock()
    mock_db.appearance_analyses.insert_one = AsyncMock()
    mock_db.skin_profiles.insert_one = AsyncMock()
    mock_db.profiles.update_one = AsyncMock()

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_skin_intelligence", AsyncMock(return_value=(mock_ai_output, "ai"))), \
         patch("server.db", mock_db):

        response = await analyze_appearance(AppearanceInput(image_base64="data:image/jpeg;base64,dGVzdA=="), dummy_user)

        assert response["mode"] == "AI"
        assert response["analysis_mode"] == "ai"
        assert response["face_shape"] == "Oval"
        assert response["skin_type"] == "Normal"
        assert "user_id" not in response
        assert "_id" not in response
        assert mock_db.appearance_analyses.insert_one.call_count == 1
        assert mock_db.skin_profiles.insert_one.call_count == 1


@pytest.mark.asyncio
async def test_analyze_appearance_endpoint_demo_fallback():
    from server import AppearanceInput, analyze_appearance

    dummy_user = {"id": "user-123", "email": "test@vybe.app", "name": "Test User"}
    mock_db = MagicMock()
    mock_db.appearance_analyses.insert_one = AsyncMock()
    mock_db.skin_profiles.insert_one = AsyncMock()
    mock_db.profiles.update_one = AsyncMock()

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.db", mock_db):

        response = await analyze_appearance(AppearanceInput(image_base64=None), dummy_user)

        assert response["mode"] == "DEMO MODE"
        assert response["analysis_mode"] == "demo"
        assert "face_shape" in response
        assert "care" in response
        assert len(response["care"]) == 3
        assert mock_db.appearance_analyses.insert_one.call_count == 1
        assert mock_db.skin_profiles.insert_one.call_count == 1


@pytest.mark.asyncio
async def test_hairstyle_endpoint_ai_success():
    from server import HairstyleInput, hairstyle

    mock_ai_output = {
        "suggestion": "Textured Quiff",
        "preference": "Short on sides, textured top",
        "result": "Personalized Textured Quiff",
        "explanation": "Custom tailored to your hair thickness.",
    }

    dummy_user = {"id": "user-123", "email": "test@vybe.app", "name": "Test User"}
    mock_db = MagicMock()
    mock_db.profiles.update_one = AsyncMock()

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_gemini", AsyncMock(return_value=mock_ai_output)), \
         patch("server.db", mock_db):

        response = await hairstyle(HairstyleInput(preference="Short on sides, textured top"), dummy_user)

        assert response["mode"] == "AI"
        assert response["suggestion"] == "Textured Quiff"
        assert response["result"] == "Personalized Textured Quiff"
        assert mock_db.profiles.update_one.call_count == 1


@pytest.mark.asyncio
async def test_hairstyle_endpoint_demo_fallback():
    from server import HairstyleInput, hairstyle

    dummy_user = {"id": "user-123", "email": "test@vybe.app", "name": "Test User"}
    mock_db = MagicMock()
    mock_db.profiles.update_one = AsyncMock()

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_gemini", AsyncMock(return_value=None)), \
         patch("server.db", mock_db):

        response = await hairstyle(HairstyleInput(preference="Modern Wolf Cut"), dummy_user)

        assert response["mode"] == "DEMO MODE"
        assert "Wolf Cut" in response["result"]
        assert response["preference"] == "Modern Wolf Cut"
        assert mock_db.profiles.update_one.call_count == 1


@pytest.mark.asyncio
async def test_fashion_endpoint_ai_success():
    from server import FashionInput, fashion

    mock_ai_output = {
        "style_match": "Vintage Streetwear",
        "occasion": "Campus",
        "top": "Washed grey boxy hoodie",
        "bottom": "Wide-leg dark denim",
        "shoes": "Retro skate sneakers",
        "accessories": "Vintage watch",
        "colors": "Faded black and indigo",
        "fit": "Relaxed silhouette",
        "signals": {"fit": "Balanced", "color": "Complementary", "proportion": "Strong", "style_match": "High"},
        "explanation": "Great proportion balance for campus comfort.",
    }

    dummy_user = {"id": "user-123", "email": "test@vybe.app", "name": "Test User"}
    mock_db = MagicMock()
    mock_db.fashion_recommendations.insert_one = AsyncMock()
    mock_db.profiles.update_one = AsyncMock()

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_gemini", AsyncMock(return_value=mock_ai_output)), \
         patch("server.db", mock_db):

        payload = FashionInput(styles=["Streetwear"], style_note="Vintage vibes", occasion="Campus")
        response = await fashion(payload, dummy_user)

        assert response["mode"] == "AI"
        assert response["style_match"] == "Vintage Streetwear"
        assert response["top"] == "Washed grey boxy hoodie"
        assert "user_id" not in response
        assert mock_db.fashion_recommendations.insert_one.call_count == 1
        assert mock_db.profiles.update_one.call_count == 1


@pytest.mark.asyncio
async def test_fashion_endpoint_demo_fallback():
    from server import FashionInput, fashion

    dummy_user = {"id": "user-123", "email": "test@vybe.app", "name": "Test User"}
    mock_db = MagicMock()
    mock_db.fashion_recommendations.insert_one = AsyncMock()
    mock_db.profiles.update_one = AsyncMock()

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_gemini", AsyncMock(return_value=None)), \
         patch("server.db", mock_db):

        payload = FashionInput(styles=["Streetwear"], style_note="", occasion="College")
        response = await fashion(payload, dummy_user)

        assert response["mode"] == "DEMO MODE"
        assert "top" in response
        assert "bottom" in response
        assert "signals" in response
        assert mock_db.fashion_recommendations.insert_one.call_count == 1
        assert mock_db.profiles.update_one.call_count == 1


# ============================================================================
# 7. Security & Sanitization Tests
# ============================================================================


def test_no_api_key_leakage_in_error_or_repr():
    secret_key = "AIzaSySecretApiKey12345XYZ"
    service = GeminiService(api_key=secret_key)
    rep = repr(service)
    assert secret_key not in rep
    assert "GeminiService" in rep


def test_decode_image_base64_invalid_graceful():
    with pytest.raises(Exception):
        decode_image_base64("not_valid_base64_content!!!???")
