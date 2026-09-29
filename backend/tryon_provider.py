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

DECART_BASE_URL = os.getenv("DECART_BASE_URL", "https://api.decart.ai")
LUCY_MODEL = os.getenv("DECART_LUCY_MODEL", "lucy-2.1")
DEFAULT_RESOLUTION = os.getenv("DECART_RESOLUTION", "720p")
DEFAULT_ENHANCE_PROMPT = os.getenv("DECART_ENHANCE_PROMPT", "true")
DEFAULT_TIMEOUT_SECONDS = float(os.getenv("DECART_TIMEOUT_SECONDS", "180"))
DEFAULT_MAX_RETRIES = int(os.getenv("DECART_MAX_RETRIES", "3"))
DEFAULT_RETRY_BACKOFF = float(os.getenv("DECART_RETRY_BACKOFF_SECONDS", "1.0"))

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


def _safe_error_detail(response: httpx.Response) -> str:
    """Safely extracts error details from an HTTP response without exposing headers or secrets."""
    try:
        data = response.json()
        if isinstance(data, dict):
            for k in ("error", "detail", "message", "description"):
                v = data.get(k)
                if isinstance(v, str) and v.strip():
                    return v.strip()
                if isinstance(v, dict) and "message" in v:
                    return str(v["message"]).strip()
    except Exception:
        pass
    return f"HTTP {response.status_code}"


class DecartLucyProvider:
    name = "decart"
    mode = "LUCY"

    def __init__(
        self,
        api_key: str,
        base_url: str = DECART_BASE_URL,
        model: str = LUCY_MODEL,
        resolution: str = DEFAULT_RESOLUTION,
        enhance_prompt: str = DEFAULT_ENHANCE_PROMPT,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_backoff: float = DEFAULT_RETRY_BACKOFF,
    ) -> None:
        self._headers = {"X-API-KEY": api_key}
        self._base = base_url.rstrip("/")
        self.model = model
        self._resolution = resolution
        self._enhance_prompt = enhance_prompt
        self._timeout = timeout
        self._max_retries = max(1, max_retries)
        self._retry_backoff = max(0.1, retry_backoff)

    async def submit(self, request: TryOnRequest) -> SubmitResult:
        files = {
            "data": (request.video_name, request.video_bytes, request.video_mime),
            "reference_image": (request.garment_name, request.garment_bytes, request.garment_mime),
            "prompt": (None, request.prompt),
            "resolution": (None, self._resolution),
            "enhance_prompt": (None, self._enhance_prompt),
        }
        for attempt in range(self._max_retries):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.post(
                        f"{self._base}/v1/jobs/{self.model}",
                        headers=self._headers,
                        files=files,
                    )
                if response.status_code in (401, 403):
                    raise ProviderError("Decart rejected the API key (invalid credentials)")
                if response.status_code == 429:
                    if attempt < self._max_retries - 1:
                        await asyncio.sleep(self._retry_backoff * (2 ** attempt))
                        continue
                    raise ProviderError("Decart rate limit exceeded. Please wait a moment and try again.")
                if response.status_code >= 500:
                    if attempt < self._max_retries - 1:
                        await asyncio.sleep(self._retry_backoff * (attempt + 1))
                        continue
                    detail = _safe_error_detail(response)
                    raise ProviderError(f"Decart server error ({detail})")
                if response.status_code >= 400:
                    detail = _safe_error_detail(response)
                    raise ProviderError(f"Decart rejected request: {detail}")
                payload = response.json()
                job_id = payload.get("job_id") or payload.get("id")
                if not job_id:
                    raise ProviderError("Decart response did not include a job_id")
                return SubmitResult(
                    provider_job_id=str(job_id),
                    mode=self.mode,
                    provider=self.name,
                    model=self.model,
                    meta={"status": payload.get("status")},
                )
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.NetworkError) as exc:
                logger.warning("Decart submit transient error (attempt %d/%d): %s", attempt + 1, self._max_retries, exc.__class__.__name__)
                if attempt < self._max_retries - 1:
                    await asyncio.sleep(self._retry_backoff * (attempt + 1))
                    continue
                raise ProviderError(f"Decart connection failed after {self._max_retries} attempts: {exc.__class__.__name__}") from exc
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(f"Decart request unexpected error: {exc.__class__.__name__}") from exc
        raise ProviderError("Decart submission failed")

    async def poll(self, provider_job_id: str) -> ProviderStatus:
        for attempt in range(self._max_retries):
            try:
                async with httpx.AsyncClient(timeout=60) as client:
                    response = await client.get(
                        f"{self._base}/v1/jobs/{provider_job_id}",
                        headers=self._headers,
                    )
                if response.status_code in (401, 403):
                    raise ProviderError("Decart rejected the API key (invalid credentials)")
                if response.status_code == 404:
                    raise ProviderError(f"Decart job {provider_job_id} not found")
                if response.status_code >= 500:
                    if attempt < self._max_retries - 1:
                        await asyncio.sleep(self._retry_backoff * (attempt + 1))
                        continue
                    raise ProviderError(f"Decart status check returned server error {response.status_code}")
                if response.status_code >= 400:
                    detail = _safe_error_detail(response)
                    raise ProviderError(f"Decart status check error: {detail}")
                payload = response.json()
                raw = str(payload.get("status", "")).lower().strip()
                if raw in {"completed", "succeeded", "done", "success"}:
                    return ProviderStatus("completed")
                if raw in {"failed", "error", "cancelled", "canceled", "rejected"}:
                    err_msg = str(
                        payload.get("error")
                        or payload.get("error_message")
                        or payload.get("detail")
                        or payload.get("message")
                        or "Generation failed"
                    )
                    return ProviderStatus("failed", error=err_msg)
                if raw in {"queued", "pending", "waiting"}:
                    return ProviderStatus("queued")
                progress = payload.get("progress")
                prog_val: Optional[float] = None
                if isinstance(progress, (int, float)):
                    prog_val = float(progress)
                    if prog_val > 1.0:
                        prog_val = prog_val / 100.0  # normalize 0..100 percentage to 0..1 float
                return ProviderStatus("processing", progress=prog_val)
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.NetworkError) as exc:
                logger.warning("Decart poll transient error (attempt %d/%d): %s", attempt + 1, self._max_retries, exc.__class__.__name__)
                if attempt < self._max_retries - 1:
                    await asyncio.sleep(self._retry_backoff * (attempt + 1))
                    continue
                raise ProviderError(f"Decart status check connection failed: {exc.__class__.__name__}") from exc
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(f"Decart status check error: {exc.__class__.__name__}") from exc
        raise ProviderError("Decart status check failed")

    async def fetch_result(self, provider_job_id: str, request: TryOnRequest) -> bytes:
        for attempt in range(self._max_retries):
            try:
                async with httpx.AsyncClient(timeout=300) as client:
                    response = await client.get(
                        f"{self._base}/v1/jobs/{provider_job_id}/content",
                        headers=self._headers,
                    )
                if response.status_code in (401, 403):
                    raise ProviderError("Decart rejected the API key (invalid credentials)")
                if response.status_code >= 500:
                    if attempt < self._max_retries - 1:
                        await asyncio.sleep(self._retry_backoff * (attempt + 1))
                        continue
                    raise ProviderError(f"Decart content download returned server error {response.status_code}")
                if response.status_code >= 400:
                    detail = _safe_error_detail(response)
                    raise ProviderError(f"Decart content download error: {detail}")
                if not response.content:
                    raise ProviderError("Decart returned empty content payload")
                return response.content
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.NetworkError) as exc:
                logger.warning("Decart content download transient error (attempt %d/%d): %s", attempt + 1, self._max_retries, exc.__class__.__name__)
                if attempt < self._max_retries - 1:
                    await asyncio.sleep(self._retry_backoff * (attempt + 1))
                    continue
                raise ProviderError(f"Decart content download failed: {exc.__class__.__name__}") from exc
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(f"Decart content download error: {exc.__class__.__name__}") from exc
        raise ProviderError("Decart content download failed")


class DemoTryOnProvider:
    """Deterministic DEMO MODE. Never pretends to be a Lucy result: it walks the real
    queued -> processing -> completed pipeline and returns the wearer's original video
    so the full upload / storage / playback flow stays testable without credentials."""

    name = "vybe-demo"
    model = "demo"
    mode = "DEMO"

    def __init__(self, seconds: Optional[float] = None) -> None:
        if seconds is None:
            self._seconds = float(os.getenv("DEMO_DURATION_SECONDS", "4.0"))
        else:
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
