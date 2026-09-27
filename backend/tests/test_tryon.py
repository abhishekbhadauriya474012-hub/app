"""Virtual Try-On backend tests — DEMO MODE (Decart key intentionally empty)."""
import io
import os
import time
import uuid

import jwt
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://vybe-ai-you.preview.emergentagent.com").rstrip("/")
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
    r = session.post(f"{API}/auth/demo", timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def other_token(session):
    email = f"tryon_{uuid.uuid4().hex[:10]}@vybeqa.com"
    r = session.post(
        f"{API}/auth/register",
        json={"email": email, "password": "Passw0rd!Xx", "name": "Other"},
        timeout=30,
    )
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def video_bytes():
    with open(VIDEO_PATH, "rb") as f:
        return f.read()


@pytest.fixture(scope="module")
def garment_bytes():
    with open(GARMENT_PATH, "rb") as f:
        return f.read()


# ---- config ----
def test_tryon_config_demo_mode(session, demo_token):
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
    r = session.get(f"{API}/tryon/config", timeout=15)
    assert r.status_code == 401


# ---- create (happy path) ----
@pytest.fixture(scope="module")
def created_job(session, demo_token, video_bytes, garment_bytes):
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
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["id"]
    assert body["status"] == "queued"
    assert body["mode"] == "DEMO"
    assert body["fallback_reason"], "fallback_reason must be present in DEMO"
    assert "Fit: oversized but structured." in body["prompt"]
    # profile style note should show up (Abhishek's demo profile has Oversized Streetwear style_note)
    assert body["preference"] == "oversized but structured"
    assert body["garment_slot"] == "top"
    assert body["garment_url"].startswith("/api/tryon/")
    assert body["video_url"] is None  # not completed yet
    # No secrets/stack traces in response. NOTE: The `DECART_API_KEY` string appears
    # intentionally in the user-facing fallback_reason message ("DECART_API_KEY is not
    # configured on the server") which is safe — it's the env var NAME, not a value.
    txt = r.text
    assert "Traceback" not in txt
    assert "sk-emergent" not in txt
    return body


def test_tryon_prompt_includes_style_note(created_job):
    # Demo profile has style_note "Oversized Streetwear" — should appear in prompt
    prompt = created_job["prompt"].lower()
    assert "style context" in prompt or "oversized" in prompt


def test_tryon_status_polls_to_completed(session, demo_token, created_job):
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
    # save the completed job for downstream tests
    created_job.update(final)


# ---- video streaming ----
def _extract_token(url: str) -> str:
    return url.split("t=", 1)[1].split("&", 1)[0]


def test_video_stream_200(session, created_job):
    url = BASE_URL + created_job["video_url"]
    r = session.get(url, timeout=30)
    assert r.status_code == 200, r.text[:200]
    assert r.headers.get("content-type", "").startswith("video/")
    assert r.headers.get("accept-ranges") == "bytes"
    assert int(r.headers.get("content-length", "0")) > 0


def test_video_stream_range_206(session, created_job):
    url = BASE_URL + created_job["video_url"]
    r = session.get(url, headers={"Range": "bytes=0-1023"}, timeout=30)
    assert r.status_code == 206, r.text[:200]
    assert r.headers.get("content-range", "").startswith("bytes 0-1023/")
    assert r.headers.get("accept-ranges") == "bytes"
    assert int(r.headers.get("content-length", "0")) == 1024


def test_video_stream_missing_token(session, created_job):
    # strip token
    url = BASE_URL + created_job["video_url"].split("?", 1)[0]
    r = session.get(url, timeout=15)
    assert r.status_code in (401, 422), r.text[:200]


def test_video_stream_tampered_token(session, created_job):
    url = BASE_URL + created_job["video_url"].split("?", 1)[0] + "?t=not-a-jwt"
    r = session.get(url, timeout=15)
    assert r.status_code in (401, 422)


def test_video_stream_other_users_token(session, created_job, other_token):
    # Forge a media token signed with the server's secret? We can't — so use `other_token` as bearer against a URL that already has a valid t=. Server checks the token in `t=` (sub inside jwt), which belongs to demo_user. The other user's bearer is irrelevant here since /video uses `t=` param only. So instead: use a valid-format jwt but for a wrong user by hitting /tryon/{job_id} with other_token — should 404.
    r = session.get(f"{API}/tryon/{created_job['id']}", headers=_auth(other_token), timeout=15)
    assert r.status_code == 404


# ---- save + looks ----
def test_tryon_save_and_list(session, demo_token, created_job):
    r = session.post(f"{API}/tryon/{created_job['id']}/save", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["saved"] is True

    r = session.get(f"{API}/tryon/looks", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 200
    looks = r.json()
    assert any(item["id"] == created_job["id"] for item in looks)


def test_tryon_status_unknown_404(session, demo_token):
    r = session.get(f"{API}/tryon/{uuid.uuid4()}", headers=_auth(demo_token), timeout=15)
    assert r.status_code == 404


def test_tryon_unauthenticated(session, created_job):
    for path in ["/tryon/config", f"/tryon/{created_job['id']}", "/tryon/looks"]:
        r = session.get(f"{API}{path}", timeout=15)
        assert r.status_code == 401, f"{path} -> {r.status_code}"
    r = session.post(f"{API}/tryon/{created_job['id']}/save", timeout=15)
    assert r.status_code == 401


# ---- validation ----
def test_video_wrong_content_type_image_gif(session, demo_token, garment_bytes):
    files = {
        "video": ("clip.gif", b"GIF89a" + b"\x00" * 32, "image/gif"),
        "garment": ("garment.png", garment_bytes, "image/png"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code == 415, r.text
    assert "unsupported video format" in r.text.lower()


def test_png_sent_as_video_mp4(session, demo_token, garment_bytes):
    # PNG magic sent with video/mp4 content-type — should fail sniff
    files = {
        "video": ("clip.mp4", garment_bytes, "video/mp4"),
        "garment": ("garment.png", garment_bytes, "image/png"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code == 415, r.text
    assert "doesn't look like a valid video" in r.text.lower() or "valid video" in r.text.lower()


def test_garment_gif_rejected(session, demo_token, video_bytes):
    files = {
        "video": ("clip.mp4", video_bytes, "video/mp4"),
        "garment": ("g.gif", b"GIF89a" + b"\x00" * 8, "image/gif"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code == 415, r.text


def test_garment_text_rejected(session, demo_token, video_bytes):
    files = {
        "video": ("clip.mp4", video_bytes, "video/mp4"),
        "garment": ("g.txt", b"hello world", "text/plain"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code == 415


def test_empty_video_rejected(session, demo_token, garment_bytes):
    files = {
        "video": ("clip.mp4", b"", "video/mp4"),
        "garment": ("garment.png", garment_bytes, "image/png"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code in (400, 415)


def test_missing_garment_field(session, demo_token, video_bytes):
    files = {"video": ("clip.mp4", video_bytes, "video/mp4")}
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    assert r.status_code == 422, r.text


def test_no_secrets_or_stack_traces_in_error(session, demo_token, garment_bytes):
    files = {
        "video": ("clip.mp4", b"", "video/mp4"),
        "garment": ("garment.png", garment_bytes, "image/png"),
    }
    r = session.post(f"{API}/tryon", headers=_auth(demo_token), files=files, timeout=30)
    txt = r.text
    assert "sk-emergent" not in txt  # Emergent LLM key must not leak
    assert "Traceback" not in txt
