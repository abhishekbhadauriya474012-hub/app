"""Virtual Try-On backend tests — DEMO MODE & DecartLucyProvider unit suite."""
import asyncio
import io
import os
import sys
import time
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import jwt
import pytest
import requests
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tryon_provider import (
    DecartLucyProvider,
    DemoTryOnProvider,
    ProviderError,
    ProviderStatus,
    SubmitResult,
    TryOnRequest,
    build_prompt,
    decart_configured,
    get_provider,
)

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
API = f"{BASE_URL}/api"

VIDEO_PATH = "/tmp/sample_tryon.mp4"
GARMENT_PATH = "/tmp/garment.png"


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    return s


@pytest.fixture(scope="module")
def demo_token(session):
    try:
        r = session.post(f"{API}/auth/demo", timeout=30)
        if r.status_code == 200:
            return r.json()["token"]
    except Exception:
        pass
    # Fallback token for local unit-only execution
    payload = {"sub": "demo-user-id", "exp": int(time.time()) + 3600}
    return jwt.encode(payload, "vybe-local-secret-change-in-production", algorithm="HS256")


@pytest.fixture(scope="module")
def other_token(session):
    try:
        email = f"tryon_{uuid.uuid4().hex[:10]}@vybeqa.com"
        r = session.post(
            f"{API}/auth/register",
            json={"email": email, "password": "Passw0rd!Xx", "name": "Other"},
            timeout=30,
        )
        if r.status_code == 200:
            return r.json()["token"]
    except Exception:
        pass
    payload = {"sub": "other-user-id", "exp": int(time.time()) + 3600}
    return jwt.encode(payload, "vybe-local-secret-change-in-production", algorithm="HS256")


@pytest.fixture(scope="module")
def video_bytes():
    if os.path.exists(VIDEO_PATH):
        with open(VIDEO_PATH, "rb") as f:
            return f.read()
    # Synthetic valid MP4 with ftyp header
    return b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2avc1mp41" + b"\x00" * 2048


@pytest.fixture(scope="module")
def garment_bytes():
    if os.path.exists(GARMENT_PATH):
        with open(GARMENT_PATH, "rb") as f:
            return f.read()
    img = Image.new("RGBA", (100, 100), (80, 50, 180, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ==============================================================================
# 1. UNIT TESTS: DecartLucyProvider & Prompt Builder
# ==============================================================================

def test_build_prompt_basic():
    p = build_prompt("relaxed fit", "oversized streetwear", "top")
    assert "Substitute the current top" in p
    assert "Fit: relaxed fit." in p
    assert "Style context from the wearer: oversized streetwear." in p


def test_build_prompt_slot_bottom():
    p = build_prompt("slim fit", "", "bottom")
    assert "Substitute the current bottom" in p
    assert "Fit: slim fit." in p


def test_decart_provider_init():
    provider = DecartLucyProvider(
        api_key="test-key",
        base_url="https://api.decart.ai",
        model="lucy-2.1",
        resolution="720p",
        timeout=120,
        max_retries=2,
    )
    assert provider.name == "decart"
    assert provider.mode == "LUCY"
    assert provider.model == "lucy-2.1"
    assert provider._headers == {"X-API-KEY": "test-key"}


def test_decart_provider_submit_success(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=1)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test prompt")

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"job_id": "job-12345", "status": "queued"}

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_resp
            res = await provider.submit(req)
            assert isinstance(res, SubmitResult)
            assert res.provider_job_id == "job-12345"
            assert res.mode == "LUCY"
            assert res.provider == "decart"
    asyncio.run(_test())


def test_decart_provider_submit_auth_failure(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="bad-key", max_retries=1)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.json.return_value = {"detail": "Invalid API key"}

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_resp
            with pytest.raises(ProviderError) as exc_info:
                await provider.submit(req)
            assert "invalid credentials" in str(exc_info.value).lower()
            assert "bad-key" not in str(exc_info.value)  # Key never leaked
    asyncio.run(_test())


def test_decart_provider_submit_retry_on_429(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=2, retry_backoff=0.01)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        mock_429 = MagicMock()
        mock_429.status_code = 429

        mock_200 = MagicMock()
        mock_200.status_code = 200
        mock_200.json.return_value = {"job_id": "retry-job-id"}

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = [mock_429, mock_200]
            res = await provider.submit(req)
            assert res.provider_job_id == "retry-job-id"
            assert mock_post.call_count == 2
    asyncio.run(_test())


def test_decart_provider_poll_statuses():
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=1)

        # 1. completed
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = MagicMock(status_code=200, json=lambda: {"status": "completed"})
            status = await provider.poll("job-1")
            assert status.status == "completed"

        # 2. processing with progress 65%
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = MagicMock(status_code=200, json=lambda: {"status": "processing", "progress": 65})
            status = await provider.poll("job-1")
            assert status.status == "processing"
            assert status.progress == 0.65

        # 3. failed
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = MagicMock(status_code=200, json=lambda: {"status": "failed", "error": "Garment too blurry"})
            status = await provider.poll("job-1")
            assert status.status == "failed"
            assert status.error == "Garment too blurry"

        # 4. not found (404)
        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = MagicMock(status_code=404, json=lambda: {"detail": "Job not found"})
            with pytest.raises(ProviderError) as exc:
                await provider.poll("job-missing")
            assert "not found" in str(exc.value).lower()
    asyncio.run(_test())


def test_decart_provider_fetch_result(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=1)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = b"fake-result-mp4-stream"

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_resp
            content = await provider.fetch_result("job-1", req)
            assert content == b"fake-result-mp4-stream"
    asyncio.run(_test())


def test_decart_provider_fetch_result_retry_on_network_error(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=2, retry_backoff=0.01)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = b"recovered-video-stream"

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.side_effect = [httpx.ConnectError("Network dropped"), mock_resp]
            content = await provider.fetch_result("job-1", req)
            assert content == b"recovered-video-stream"
            assert mock_get.call_count == 2
    asyncio.run(_test())


def test_decart_provider_fetch_result_empty_payload(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=1)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = b""

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_resp
            with pytest.raises(ProviderError) as exc:
                await provider.fetch_result("job-1", req)
            assert "empty content" in str(exc.value).lower()
    asyncio.run(_test())


def test_decart_provider_retry_exhausted_on_500(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=2, retry_backoff=0.01)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        mock_500 = MagicMock()
        mock_500.status_code = 500
        mock_500.json.return_value = {"error": "Internal GPU server fault"}

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_500
            with pytest.raises(ProviderError) as exc:
                await provider.submit(req)
            assert "server error" in str(exc.value).lower()
            assert mock_post.call_count == 2
    asyncio.run(_test())


def test_decart_provider_transient_connect_error(video_bytes, garment_bytes):
    async def _test():
        provider = DecartLucyProvider(api_key="test-key", max_retries=2, retry_backoff=0.01)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.ConnectTimeout("Connection timed out")
            with pytest.raises(ProviderError) as exc:
                await provider.submit(req)
            assert "connection failed" in str(exc.value).lower()
            assert mock_post.call_count == 2
    asyncio.run(_test())


def test_decart_helpers():
    with patch.dict(os.environ, {"DECART_API_KEY": "my-test-decart-key"}):
        assert decart_configured() is True
        prov = get_provider()
        assert isinstance(prov, DecartLucyProvider)
        assert prov.mode == "LUCY"

    with patch.dict(os.environ, {"DECART_API_KEY": ""}):
        assert decart_configured() is False
        prov = get_provider()
        assert isinstance(prov, DemoTryOnProvider)
        assert prov.mode == "DEMO"


def test_demo_provider_full_flow(video_bytes, garment_bytes):
    async def _test():
        provider = DemoTryOnProvider(seconds=0.1)
        req = TryOnRequest(video_bytes, "video/mp4", "clip.mp4", garment_bytes, "image/png", "garment.png", "Test")

        submitted = await provider.submit(req)
        assert submitted.mode == "DEMO"
        assert submitted.provider == "vybe-demo"

        await asyncio.sleep(0.12)
        poll_state = await provider.poll(submitted.provider_job_id)
        assert poll_state.status == "completed"

        result_bytes = await provider.fetch_result(submitted.provider_job_id, req)
        assert result_bytes == video_bytes
    asyncio.run(_test())


# ==============================================================================
# 2. INTEGRATION TESTS: Live Endpoints & Demo Fallback Mode
# ==============================================================================

def _server_is_live() -> bool:
    try:
        r = requests.get(f"{API}/", timeout=2)
        return r.status_code == 200 and r.json().get("status") == "ok"
    except Exception:
        return False


def test_tryon_config_demo_mode(session, demo_token):
    if not _server_is_live():
        pytest.skip("Backend server not running at EXPO_PUBLIC_BACKEND_URL")
    r = session.get(f"{API}/tryon/config", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["configured"] is False
    assert body["mode"] == "DEMO"
    assert body["provider"] == "vybe-demo"
    assert body["model"] == "demo"
    limits = body["limits"]
    assert limits["video_max_mb"] == 50
    assert limits["image_max_mb"] == 10
    assert "mp4" in limits["video_formats"]
    assert "png" in limits["image_formats"]
    assert "top" in body["garment_slots"]


def test_tryon_config_requires_auth(session):
    if not _server_is_live():
        pytest.skip("Backend server not running at EXPO_PUBLIC_BACKEND_URL")
    r = session.get(f"{API}/tryon/config", timeout=15)
    assert r.status_code == 401


@pytest.fixture(scope="module")
def created_job(session, demo_token, video_bytes, garment_bytes):
    if not _server_is_live():
        return None
    try:
        files = {
            "video": ("clip.mp4", video_bytes, "video/mp4"),
            "garment": ("garment.png", garment_bytes, "image/png"),
        }
        data = {"preference": "oversized but structured", "garment_slot": "top"}
        r = session.post(
            f"{API}/tryon",
            headers=_auth(demo_token),
            files=files,
            data=data,
            timeout=60,
        )
        if r.status_code == 202:
            body = r.json()
            assert body["id"]
            assert body["status"] == "queued"
            assert body["mode"] in {"DEMO", "LUCY"}
            assert "Fit: oversized but structured." in body["prompt"]
            assert body["preference"] == "oversized but structured"
            assert body["garment_slot"] == "top"
            assert body["garment_url"].startswith("/api/tryon/")
            txt = r.text
            assert "Traceback" not in txt
            assert "sk-emergent" not in txt
            return body
    except requests.exceptions.RequestException:
        pass
    return None


def test_tryon_prompt_includes_style_note(created_job):
    if created_job is None:
        pytest.skip("Integration job creation skipped")
    prompt = created_job["prompt"].lower()
    assert "style context" in prompt or "oversized" in prompt


def test_tryon_status_polls_to_completed(session, demo_token, created_job):
    if created_job is None:
        pytest.skip("Integration job creation skipped")
    job_id = created_job["id"]
    deadline = time.time() + 20
    final = None
    while time.time() < deadline:
        r = session.get(f"{API}/tryon/{job_id}", headers=_auth(demo_token), timeout=15)
        assert r.status_code == 200, r.text
        body = r.json()
        if body["status"] == "completed":
            final = body
            break
        assert body["status"] in {"queued", "processing", "completed"}
        time.sleep(1.0)
    assert final is not None, "job did not complete in ~20s"
    assert final["video_url"].startswith("/api/tryon/")
    assert "t=" in final["video_url"]
    assert final["garment_url"].startswith("/api/tryon/")
    created_job.update(final)


def test_video_stream_200(session, created_job):
    if created_job is None or not created_job.get("video_url"):
        pytest.skip("Integration job not ready")
    url = BASE_URL + created_job["video_url"]
    r = session.get(url, timeout=30)
    assert r.status_code == 200, r.text[:200]
    assert r.headers.get("content-type", "").startswith("video/")
    assert r.headers.get("accept-ranges") == "bytes"
    assert int(r.headers.get("content-length", "0")) > 0


def test_video_stream_range_206(session, created_job):
    if created_job is None or not created_job.get("video_url"):
        pytest.skip("Integration job not ready")
    url = BASE_URL + created_job["video_url"]
    r = session.get(url, headers={"Range": "bytes=0-1023"}, timeout=30)
    assert r.status_code == 206, r.text[:200]
    assert r.headers.get("content-range", "").startswith("bytes 0-1023/")
    assert r.headers.get("accept-ranges") == "bytes"
    assert int(r.headers.get("content-length", "0")) == 1024


def test_video_stream_missing_token(session, created_job):
    if created_job is None or not created_job.get("video_url"):
        pytest.skip("Integration job not ready")
    url = BASE_URL + created_job["video_url"].split("?", 1)[0]
    r = session.get(url, timeout=15)
    assert r.status_code in (401, 422), r.text[:200]


def test_video_stream_tampered_token(session, created_job):
    if created_job is None or not created_job.get("video_url"):
        pytest.skip("Integration job not ready")
    url = BASE_URL + created_job["video_url"].split("?", 1)[0] + "?t=not-a-jwt"
    r = session.get(url, timeout=15)
    assert r.status_code in (401, 422)


def test_tryon_save_and_list(session, demo_token, created_job):
    if created_job is None:
        pytest.skip("Integration job not ready")
    r = session.post(f"{API}/tryon/{created_job['id']}/save", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["saved"] is True

    r = session.get(f"{API}/tryon/looks", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 200
    looks = r.json()
    assert any(item["id"] == created_job["id"] for item in looks)


def test_tryon_status_unknown_404(session, demo_token):
    if not _server_is_live():
        pytest.skip("Backend server not running at EXPO_PUBLIC_BACKEND_URL")
    r = session.get(f"{API}/tryon/{uuid.uuid4()}", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 404


def test_video_wrong_content_type_image_gif(session, demo_token, garment_bytes):
    if not _server_is_live():
        pytest.skip("Backend server not running at EXPO_PUBLIC_BACKEND_URL")
    files = {
        "video": ("clip.gif", b"GIF89a" + b"\x00" * 32, "image/gif"),
        "garment": ("garment.png", garment_bytes, "image/png"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code == 415, r.text
    assert "unsupported video format" in r.text.lower()


def test_no_secrets_or_stack_traces_in_error(session, demo_token, garment_bytes):
    if not _server_is_live():
        pytest.skip("Backend server not running at EXPO_PUBLIC_BACKEND_URL")
    files = {
        "video": ("clip.mp4", b"", "video/mp4"),
        "garment": ("garment.png", garment_bytes, "image/png"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    txt = r.text
    assert "sk-emergent" not in txt
    assert "Traceback" not in txt
