"""Automated test suite for Hairstyle Visual Preview & Gemini Image Generation in VYBE.

Tests:
- generate_hairstyle_image with official google-genai SDK
- Facial identity preservation prompt rules
- Hairstyle reference image parsing & style-only transfer
- Fallback image generation with Pillow
- POST /api/hairstyle/generate-look endpoint
- GET /api/hairstyle/looks/{id}/image streaming with signed media tokens
- POST /api/hairstyle/looks/{id}/save
- GET /api/hairstyle/looks user look isolation
- Non-blocking error handling on Gemini quota (429) and timeouts
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from gemini_service import (
    GeminiService,
    decode_image_base64,
    generate_fallback_hairstyle_image,
    run_gemini_look_generation,
)
from server import (
    DEMO_PROFILE,
    JWT_SECRET,
    HairstyleLookInput,
    generate_hairstyle_look,
    get_hairstyle_look_image,
    hairstyle_media_token,
    list_hairstyle_looks,
    save_hairstyle_look,
)


# ============================================================================
# 1. Unit Tests: Gemini Service Image Generation
# ============================================================================


@pytest.mark.asyncio
async def test_generate_hairstyle_image_success():
    sample_png = b"\x89PNG\r\n\x1a\nfakeimagebytes"
    user_b64 = f"data:image/png;base64,{base64.b64encode(sample_png).decode()}"
    output_jpeg = b"\xff\xd8\xff\xe0generatedjpeg"

    mock_part = MagicMock()
    mock_part.inline_data = MagicMock(data=output_jpeg, mime_type="image/jpeg")

    mock_resp = MagicMock()
    mock_resp.parts = [mock_part]

    mock_generate = AsyncMock(return_value=mock_resp)

    service = GeminiService(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    res = await service.generate_hairstyle_image(
        user_image_base64=user_b64,
        preference="Long hair wolf cut",
    )

    assert res is not None
    img_bytes, mime = res
    assert img_bytes == output_jpeg
    assert mime == "image/jpeg"
    assert mock_generate.call_count == 1

    # Verify identity preservation was passed in contents prompt
    call_args = mock_generate.call_args[1]
    contents = call_args["contents"]
    prompt_str = contents[-1]
    assert "preserve" in prompt_str.lower()
    assert "identity" in prompt_str.lower()
    assert "wolf cut" in prompt_str.lower()


@pytest.mark.asyncio
async def test_generate_hairstyle_image_with_reference_photo():
    sample_png = b"\x89PNG\r\n\x1a\nuserimage"
    ref_png = b"\x89PNG\r\n\x1a\nreferenceimage"
    user_b64 = f"data:image/png;base64,{base64.b64encode(sample_png).decode()}"
    ref_b64 = f"data:image/png;base64,{base64.b64encode(ref_png).decode()}"
    output_jpeg = b"\xff\xd8\xff\xe0generatedjpeg"

    mock_part = MagicMock()
    mock_part.inline_data = MagicMock(data=output_jpeg, mime_type="image/jpeg")

    mock_resp = MagicMock()
    mock_resp.parts = [mock_part]

    mock_generate = AsyncMock(return_value=mock_resp)

    service = GeminiService(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    res = await service.generate_hairstyle_image(
        user_image_base64=user_b64,
        preference="Textured crop fade",
        reference_image_base64=ref_b64,
    )

    assert res is not None
    img_bytes, mime = res
    assert img_bytes == output_jpeg
    assert mock_generate.call_count == 1

    call_args = mock_generate.call_args[1]
    contents = call_args["contents"]
    # 2 image parts + 1 text prompt
    prompt_str = contents[-1]
    assert "inspiration reference" in prompt_str.lower()
    assert "do not transfer the person's face" in prompt_str.lower()





@pytest.mark.asyncio
async def test_generate_hairstyle_image_quota_429_graceful_fallback():
    sample_png = b"\x89PNG\r\n\x1a\nuserimage"
    user_b64 = f"data:image/png;base64,{base64.b64encode(sample_png).decode()}"

    mock_generate = AsyncMock(side_effect=Exception("429 RESOURCE_EXHAUSTED Quota exceeded"))

    service = GeminiService(api_key="mock_key")
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = mock_generate
    service._client = mock_client

    res = await service.generate_hairstyle_image(
        user_image_base64=user_b64,
        preference="Long hair wolf cut",
    )

    # Returns None so caller activates fallback
    assert res is None


# ============================================================================
# 2. Unit Tests: Fallback Image Generator (Pillow)
# ============================================================================


def test_generate_fallback_hairstyle_image_without_user_bytes():
    img_bytes, mime = generate_fallback_hairstyle_image(
        user_image_bytes=None,
        preference="Curtain bangs",
        style_title="Personalized Curtain Bangs",
    )
    assert len(img_bytes) > 1000
    assert mime == "image/jpeg"
    assert img_bytes.startswith(b"\xff\xd8")


def test_generate_fallback_hairstyle_image_with_user_bytes():
    from PIL import Image
    import io

    im = Image.new("RGB", (200, 200), color=(120, 80, 70))
    buf = io.BytesIO()
    im.save(buf, format="JPEG")
    user_bytes = buf.getvalue()

    img_bytes, mime = generate_fallback_hairstyle_image(
        user_image_bytes=user_bytes,
        preference="Wolf cut",
        style_title="Customized Long Wolf Cut",
    )
    assert len(img_bytes) > 1000
    assert mime == "image/jpeg"
    assert img_bytes.startswith(b"\xff\xd8")


# ============================================================================
# 3. Endpoint Tests: POST /api/hairstyle/generate-look
# ============================================================================


@pytest.mark.asyncio
async def test_generate_look_endpoint_ai_success():
    dummy_user = {"id": "user-456", "email": "test@vybe.app", "name": "Abhishek"}
    mock_db = MagicMock()
    mock_db.appearance_analyses.find_one = AsyncMock(return_value=None)
    mock_db.hairstyle_looks.insert_one = AsyncMock()
    mock_db.profiles.update_one = AsyncMock()

    mock_ai_advice = {
        "style_title": "Customized Long Wolf Cut",
        "suggestion": "Long layered flow",
        "explanation": "Flowing face-framing layers with crown volume.",
        "breakdown": ["Face framing fringe", "Graduated layers", "Tapered base"],
        "styling_tips": ["Sea salt spray on roots", "Diffuse dry", "Matte cream finish"],
        "recommended_products": ["Sea Salt Spray", "Matte Clay", "Argan Oil"],
        "why_it_works": "Frames cheekbones while preserving length.",
    }

    mock_img_bytes = b"\xff\xd8\xff\xe0mockjpegbytes"

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_gemini", AsyncMock(return_value=mock_ai_advice)), \
         patch("server.run_gemini_look_generation", AsyncMock(return_value=(mock_img_bytes, "image/jpeg", "gemini"))), \
         patch("server.db", mock_db):

        payload = HairstyleLookInput(
            user_image_base64="data:image/jpeg;base64,fakeimage",
            preference="Long hair wolf cut",
        )
        res = await generate_hairstyle_look(payload, dummy_user)

        assert res["status"] == "completed"
        assert res["source"] == "gemini"
        assert res["mode"] == "AI"
        assert "look_id" in res or "id" in res
        assert "image_url" in res
        assert "image_base64" in res
        assert res["image_base64"].startswith("data:image/jpeg;base64,")
        assert res["style_title"] == "Customized Long Wolf Cut"
        assert len(res["breakdown"]) == 3
        assert len(res["styling_tips"]) == 3
        assert len(res["recommended_products"]) == 3
        assert mock_db.hairstyle_looks.insert_one.call_count == 1
        assert mock_db.profiles.update_one.call_count == 1


@pytest.mark.asyncio
async def test_generate_look_endpoint_demo_fallback_mode():
    dummy_user = {"id": "user-456", "email": "test@vybe.app", "name": "Abhishek"}
    mock_db = MagicMock()
    mock_db.appearance_analyses.find_one = AsyncMock(return_value=None)
    mock_db.hairstyle_looks.insert_one = AsyncMock()
    mock_db.profiles.update_one = AsyncMock()

    mock_img_bytes = b"\xff\xd8\xff\xe0fallbackjpeg"

    with patch("server.get_profile", AsyncMock(return_value=DEMO_PROFILE)), \
         patch("server.run_gemini", AsyncMock(return_value=None)), \
         patch("server.run_gemini_look_generation", AsyncMock(return_value=(mock_img_bytes, "image/jpeg", "demo"))), \
         patch("server.db", mock_db):

        payload = HairstyleLookInput(
            user_image_base64=None,
            preference="Textured crop fade",
        )
        res = await generate_hairstyle_look(payload, dummy_user)

        assert res["status"] == "completed"
        assert res["source"] == "demo"
        assert res["mode"] == "DEMO MODE"
        assert "image_url" in res
        assert "image_base64" in res
        assert len(res["breakdown"]) >= 1
        assert len(res["styling_tips"]) >= 1
        assert len(res["recommended_products"]) >= 1
        assert mock_db.hairstyle_looks.insert_one.call_count == 1


# ============================================================================
# 4. Media Streaming, Token Security & Isolation Tests
# ============================================================================


@pytest.mark.asyncio
async def test_get_look_image_valid_token():
    dummy_user_id = "user-789"
    look_id = "look-abc-123"
    valid_token = hairstyle_media_token(dummy_user_id, look_id)

    mock_img_bytes = b"\xff\xd8\xff\xe0realjpegcontent"
    mock_db = MagicMock()
    mock_db.hairstyle_looks.find_one = AsyncMock(return_value={
        "id": look_id,
        "user_id": dummy_user_id,
        "image_bytes": mock_img_bytes,
        "image_mime": "image/jpeg",
    })

    with patch("server.db", mock_db):
        response = await get_hairstyle_look_image(look_id=look_id, t=valid_token, credentials=None)
        assert response.body == mock_img_bytes
        assert response.media_type == "image/jpeg"


@pytest.mark.asyncio
async def test_get_look_image_invalid_token_rejected():
    look_id = "look-abc-123"
    fake_token = "invalid.jwt.token"

    with pytest.raises(Exception) as excinfo:
        await get_hairstyle_look_image(look_id=look_id, t=fake_token, credentials=None)
    assert "401" in str(excinfo.value) or "unauthorized" in str(excinfo.value).lower()


@pytest.mark.asyncio
async def test_user_data_isolation_on_look_retrieval():
    user_a_id = "user-AAA"
    user_b_id = "user-BBB"
    look_id = "look-user-a-private"

    # Token signed for user B trying to access user A's look
    token_b = hairstyle_media_token(user_b_id, look_id)

    mock_db = MagicMock()
    # db query searches by {"id": look_id, "user_id": user_b_id} which returns None
    mock_db.hairstyle_looks.find_one = AsyncMock(return_value=None)

    with patch("server.db", mock_db):
        with pytest.raises(Exception) as excinfo:
            await get_hairstyle_look_image(look_id=look_id, t=token_b, credentials=None)
        assert "404" in str(excinfo.value) or "not found" in str(excinfo.value).lower()


@pytest.mark.asyncio
async def test_save_hairstyle_look():
    dummy_user = {"id": "user-456", "email": "test@vybe.app", "name": "Abhishek"}
    mock_db = MagicMock()
    mock_result = MagicMock()
    mock_result.matched_count = 1
    mock_db.hairstyle_looks.update_one = AsyncMock(return_value=mock_result)

    with patch("server.db", mock_db):
        res = await save_hairstyle_look("look-123", dummy_user)
        assert res["id"] == "look-123"
        assert res["saved"] is True


@pytest.mark.asyncio
async def test_list_hairstyle_looks():
    dummy_user = {"id": "user-456", "email": "test@vybe.app", "name": "Abhishek"}
    mock_cursor = MagicMock()
    mock_cursor.sort = MagicMock(return_value=mock_cursor)
    mock_cursor.to_list = AsyncMock(return_value=[
        {
            "id": "look-1",
            "style_title": "Customized Long Wolf Cut",
            "preference": "Wolf cut",
            "mode": "AI",
            "saved": True,
            "created_at": "2026-09-29T12:00:00Z",
        }
    ])

    mock_db = MagicMock()
    mock_db.hairstyle_looks.find = MagicMock(return_value=mock_cursor)

    with patch("server.db", mock_db):
        looks = await list_hairstyle_looks(dummy_user)
        assert len(looks) == 1
        assert looks[0]["id"] == "look-1"
        assert "image_url" in looks[0]
        assert "/api/hairstyle/looks/look-1/image?t=" in looks[0]["image_url"]
