"""Virtual try-on provider abstraction.

The Fashion UI only talks to the VYBE backend. The backend talks to a provider
through this small interface so Lucy 2.1 / Decart can be swapped or upgraded
without touching the frontend flow.

Decart contract (https://docs.platform.decart.ai/api-reference/lucy-21):
  POST https://api.decart.ai/v1/jobs/lucy-2.1   multipart: data, reference_image, prompt, resolution, enhance_prompt
  GET  https://api.decart.ai/v1/jobs/{job_id}   -> {"status": "queued|processing|completed|failed", ...}
  GET  https://api.decart.ai/v1/jobs/{job_id}/content -> binary MP4
Auth header: X-API-KEY
"""
from __future__ import annotations

import asyncio
import logging
import os
import uuid
from dataclasses import dataclass, field
from typing import Optional, Protocol

import httpx

logger = logging.getLogger("vybe.tryon")

DECART_BASE_URL = "https://api.decart.ai"
LUCY_MODEL = "lucy-2.1"

GARMENT_SLOTS = {
    "top": "the current top",
    "bottom": "the current bottom",
    "full": "the current outfit",
}


class ProviderError(Exception):
    """Raised when the provider cannot be used. Message is safe to log, never returned raw to clients."""


@dataclass
class TryOnRequest:
    video_bytes: bytes
    video_mime: str
    video_name: str
    garment_bytes: bytes
    garment_mime: str
    garment_name: str
    prompt: str


@dataclass
class ProviderStatus:
    status: str  # queued | processing | completed | failed
    error: Optional[str] = None
    progress: Optional[float] = None  # only when the provider reports it


@dataclass
class SubmitResult:
    provider_job_id: str
    mode: str  # LUCY | DEMO
    provider: str
    model: str
    meta: dict = field(default_factory=dict)


class TryOnProvider(Protocol):
    name: str
    model: str
    mode: str

    async def submit(self, request: TryOnRequest) -> SubmitResult: ...

    async def poll(self, provider_job_id: str) -> ProviderStatus: ...

    async def fetch_result(self, provider_job_id: str, request: TryOnRequest) -> bytes: ...


def build_prompt(preference: str, style_note: str = "", garment_slot: str = "top") -> str:
    """Explicit try-on preference leads; the saved VYBE style note is added as context only."""
    target = GARMENT_SLOTS.get(garment_slot, GARMENT_SLOTS["top"])
    parts = [f"Substitute {target} with the garment in the reference image."]
    preference = (preference or "").strip()
    style_note = (style_note or "").strip()
    if preference:
        parts.append(f"Fit: {preference.rstrip('.')}.")
    if style_note and style_note.lower() != preference.lower():
        parts.append(f"Style context from the wearer: {style_note.rstrip('.')}.")
    parts.append("Keep the person, pose, motion and background natural.")
    return " ".join(parts)


class DecartLucyProvider:
    name = "decart"
    model = LUCY_MODEL
    mode = "LUCY"

    def __init__(self, api_key: str, base_url: str = DECART_BASE_URL) -> None:
        self._headers = {"X-API-KEY": api_key}
        self._base = base_url.rstrip("/")

    async def submit(self, request: TryOnRequest) -> SubmitResult:
        files = {
            "data": (request.video_name, request.video_bytes, request.video_mime),
            "reference_image": (request.garment_name, request.garment_bytes, request.garment_mime),
            "prompt": (None, request.prompt),
            "resolution": (None, "720p"),
            "enhance_prompt": (None, "true"),
        }
        try:
            async with httpx.AsyncClient(timeout=180) as client:
                response = await client.post(f"{self._base}/v1/jobs/{LUCY_MODEL}", headers=self._headers, files=files)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Decart request failed: {exc.__class__.__name__}") from exc
        if response.status_code in (401, 403):
            raise ProviderError("Decart rejected the API key (invalid credentials)")
        if response.status_code >= 400:
            raise ProviderError(f"Decart returned HTTP {response.status_code}")
        payload = response.json()
        job_id = payload.get("job_id") or payload.get("id")
        if not job_id:
            raise ProviderError("Decart response did not include a job_id")
        return SubmitResult(provider_job_id=str(job_id), mode=self.mode, provider=self.name, model=self.model, meta={"status": payload.get("status")})

    async def poll(self, provider_job_id: str) -> ProviderStatus:
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.get(f"{self._base}/v1/jobs/{provider_job_id}", headers=self._headers)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Decart status check failed: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"Decart status check returned HTTP {response.status_code}")
        payload = response.json()
        raw = str(payload.get("status", "")).lower()
        if raw == "completed":
            return ProviderStatus("completed")
        if raw in {"failed", "error", "cancelled", "canceled"}:
            return ProviderStatus("failed", error=str(payload.get("error") or payload.get("message") or "Generation failed"))
        if raw in {"queued", "pending"}:
            return ProviderStatus("queued")
        progress = payload.get("progress")
        return ProviderStatus("processing", progress=float(progress) if isinstance(progress, (int, float)) else None)

    async def fetch_result(self, provider_job_id: str, request: TryOnRequest) -> bytes:
        try:
            async with httpx.AsyncClient(timeout=300) as client:
                response = await client.get(f"{self._base}/v1/jobs/{provider_job_id}/content", headers=self._headers)
        except httpx.HTTPError as exc:
            raise ProviderError(f"Decart content download failed: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"Decart content download returned HTTP {response.status_code}")
        return response.content


class DemoTryOnProvider:
    """Deterministic DEMO MODE. Never pretends to be a Lucy result: it walks the real
    queued -> processing -> completed pipeline and returns the wearer's original video
    so the full upload / storage / playback flow stays testable without credentials."""

    name = "vybe-demo"
    model = "demo"
    mode = "DEMO"

    def __init__(self, seconds: float = 4.0) -> None:
        self._seconds = seconds
        self._started: dict[str, float] = {}

    async def submit(self, request: TryOnRequest) -> SubmitResult:
        job_id = f"demo-{uuid.uuid4()}"
        self._started[job_id] = asyncio.get_running_loop().time()
        return SubmitResult(provider_job_id=job_id, mode=self.mode, provider=self.name, model=self.model)

    async def poll(self, provider_job_id: str) -> ProviderStatus:
        started = self._started.get(provider_job_id)
        if started is None:
            return ProviderStatus("completed")
        elapsed = asyncio.get_running_loop().time() - started
        if elapsed < self._seconds * 0.35:
            return ProviderStatus("queued")
        if elapsed < self._seconds:
            return ProviderStatus("processing")
        self._started.pop(provider_job_id, None)
        return ProviderStatus("completed")

    async def fetch_result(self, provider_job_id: str, request: TryOnRequest) -> bytes:
        return request.video_bytes


def decart_configured() -> bool:
    return bool(os.getenv("DECART_API_KEY", "").strip())


def get_provider() -> TryOnProvider:
    key = os.getenv("DECART_API_KEY", "").strip()
    if key:
        return DecartLucyProvider(key)
    return DemoTryOnProvider()


demo_provider = DemoTryOnProvider()
