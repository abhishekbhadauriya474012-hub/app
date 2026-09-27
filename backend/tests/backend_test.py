"""VYBE backend regression tests (Jan 2026)."""
import base64
import io
import os
import time
import uuid

import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://vybe-ai-you.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


def _rand_email() -> str:
    return f"test_{uuid.uuid4().hex[:10]}@vybeqa.com"


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def demo_ctx(session):
    r = session.post(f"{API}/auth/demo", timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("token")
    assert data.get("user", {}).get("email") == "demo@vybe.app"
    assert data.get("profile", {}).get("name") == "Abhishek"
    return data


@pytest.fixture(scope="module")
def user_a(session):
    email = _rand_email()
    payload = {"email": email, "password": "Passw0rd!Aa", "name": "Alice"}
    r = session.post(f"{API}/auth/register", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("token")
    data["email"] = email
    data["password"] = payload["password"]
    return data


@pytest.fixture(scope="module")
def user_b(session):
    email = _rand_email()
    payload = {"email": email, "password": "Passw0rd!Bb", "name": "Bob"}
    r = session.post(f"{API}/auth/register", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    data["email"] = email
    return data


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


# Health
def test_root(session):
    r = session.get(f"{API}/", timeout=15)
    assert r.status_code == 200
    body = r.json()
    assert body.get("status") == "ok"


# Auth
def test_login_with_registered(session, user_a):
    r = session.post(f"{API}/auth/login", json={"email": user_a["email"], "password": user_a["password"]}, timeout=15)
    assert r.status_code == 200, r.text
    assert r.json().get("token")


def test_me_returns_user(session, user_a):
    r = session.get(f"{API}/me", headers=_auth(user_a["token"]), timeout=15)
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["email"] == user_a["email"]


# Profile & fitness
def test_profile_update_recomputes_fitness(session, user_a):
    base = {"age": 25, "gender": "Male", "height_cm": 180, "weight_kg": 75, "activity_level": "Moderately Active"}

    r = session.put(f"{API}/profile", json={**base, "goal": "Fat Loss"}, headers=_auth(user_a["token"]), timeout=20)
    assert r.status_code == 200, r.text
    fat_loss = r.json()["fitness"]
    assert "bmi" in fat_loss and "bmr" in fat_loss and "calories" in fat_loss and "water_l" in fat_loss

    r = session.put(f"{API}/profile", json={**base, "goal": "Maintain"}, headers=_auth(user_a["token"]), timeout=20)
    maintain = r.json()["fitness"]

    r = session.put(f"{API}/profile", json={**base, "goal": "Weight Gain"}, headers=_auth(user_a["token"]), timeout=20)
    gain = r.json()["fitness"]

    assert fat_loss["calories"] < maintain["calories"] < gain["calories"]
    assert fat_loss["protein_g"] > 0 and fat_loss["carbs_g"] > 0 and fat_loss["fat_g"] > 0


# Weight logs
def test_weight_log_create_and_list(session, user_a):
    payload = {"weight_kg": 74.5, "logged_date": "2026-01-05"}
    r = session.post(f"{API}/weight-logs", json=payload, headers=_auth(user_a["token"]), timeout=15)
    assert r.status_code == 200, r.text
    assert r.json()["weight_kg"] == 74.5

    r = session.get(f"{API}/weight-logs", headers=_auth(user_a["token"]), timeout=15)
    assert r.status_code == 200
    logs = r.json()
    assert any(item["logged_date"] == "2026-01-05" and item["weight_kg"] == 74.5 for item in logs)


# Appearance
APPEARANCE_KEYS = {"face_shape", "skin_type", "hair_texture", "hair_thickness", "hair_length", "visible_concerns", "care"}


def _valid_jpeg_b64() -> str:
    """Small JPEG with real features (gradients + shapes)."""
    img = Image.new("RGB", (96, 96), (200, 180, 170))
    px = img.load()
    for x in range(96):
        for y in range(96):
            px[x, y] = ((x * 3) % 255, (y * 2 + 40) % 255, ((x + y) * 4) % 255)
    # add a "face-ish" oval region contrast
    for x in range(30, 70):
        for y in range(20, 80):
            px[x, y] = (220, 190, 170)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def test_appearance_empty_body(session, user_a):
    r = session.post(f"{API}/appearance/analyze", json={}, headers=_auth(user_a["token"]), timeout=45)
    assert r.status_code == 200, r.text
    body = r.json()
    assert APPEARANCE_KEYS.issubset(body.keys())
    assert isinstance(body["visible_concerns"], list)
    assert isinstance(body["care"], list) and len(body["care"]) >= 1
    assert body.get("mode") in {"AI", "DEMO MODE"}


def test_appearance_with_image(session, user_a):
    r = session.post(f"{API}/appearance/analyze", json={"image_base64": _valid_jpeg_b64()}, headers=_auth(user_a["token"]), timeout=60)
    assert r.status_code == 200, r.text
    body = r.json()
    assert APPEARANCE_KEYS.issubset(body.keys())


# Hairstyle
def test_hairstyle_wolf_cut(session, user_a):
    r = session.post(f"{API}/hairstyle", json={"preference": "I want a wolf cut"}, headers=_auth(user_a["token"]), timeout=45)
    assert r.status_code == 200, r.text
    body = r.json()
    for key in ("mode", "suggestion", "preference", "result", "explanation"):
        assert key in body
    assert "wolf" in body["result"].lower(), f"expected wolf reference, got: {body['result']}"


# Fashion
def test_fashion_recommend(session, user_a):
    payload = {"styles": ["Streetwear", "Oversized"], "style_note": "not too baggy", "occasion": "College"}
    r = session.post(f"{API}/fashion/recommend", json=payload, headers=_auth(user_a["token"]), timeout=45)
    assert r.status_code == 200, r.text
    body = r.json()
    for key in ("mode", "style_match", "occasion", "top", "bottom", "shoes", "accessories", "colors", "fit", "signals", "explanation"):
        assert key in body, f"missing {key}"
    for k in ("fit", "color", "proportion", "style_match"):
        assert k in body["signals"]


# Persistence
def test_persistence_via_me(session, user_a):
    r = session.get(f"{API}/me", headers=_auth(user_a["token"]), timeout=15)
    assert r.status_code == 200
    profile = r.json()["profile"]
    assert profile.get("goal") == "Weight Gain"
    assert profile.get("styles") == ["Streetwear", "Oversized"]
    assert profile.get("style_note") == "not too baggy"


# Auth isolation
def test_isolation_weight_logs(session, user_b):
    r = session.get(f"{API}/weight-logs", headers=_auth(user_b["token"]), timeout=15)
    assert r.status_code == 200
    # user B should have empty logs (fresh user)
    assert r.json() == []


def test_isolation_appearance_latest(session, user_b):
    r = session.get(f"{API}/appearance/latest", headers=_auth(user_b["token"]), timeout=15)
    assert r.status_code == 200
    assert r.json() in (None, {})


def test_unauthorized_me(session):
    r = session.get(f"{API}/me", timeout=15)
    assert r.status_code == 401


def test_register_duplicate_email(session, user_a):
    r = session.post(f"{API}/auth/register", json={"email": user_a["email"], "password": "Passw0rd!!", "name": "Dup"}, timeout=15)
    assert r.status_code == 409


def test_login_wrong_password(session, user_a):
    r = session.post(f"{API}/auth/login", json={"email": user_a["email"], "password": "wrongpassword1"}, timeout=15)
    assert r.status_code == 401
