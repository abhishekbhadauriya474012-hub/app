"""Virtual Try-On routes (Fashion → ✨ Virtual Try-On).

Frontend → VYBE backend → provider (Lucy 2.1 / Decart or DEMO) → GridFS → authenticated stream → player.
Secrets never leave the server: the frontend only receives VYBE job ids and short-lived media tokens.
"""
from __future__ import annotations

import asyncio
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

import jwt
from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase, AsyncIOMotorGridFSBucket

from tryon_provider import (
    GARMENT_SLOTS,
    DemoTryOnProvider,
    ProviderError,
    TryOnProvider,
    TryOnRequest,
    build_prompt,
    decart_configured,
    demo_provider,
    get_provider,
)

logger = logging.getLogger("vybe.tryon")

MAX_VIDEO_BYTES = int(os.getenv("TRYON_MAX_VIDEO_MB", "50")) * 1024 * 1024
MAX_IMAGE_BYTES = int(os.getenv("TRYON_MAX_IMAGE_MB", "10")) * 1024 * 1024
VIDEO_TYPES = {"video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm"}
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
VIDEO_BY_EXT = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
IMAGE_BY_EXT = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MEDIA_TOKEN_HOURS = int(os.getenv("TRYON_MEDIA_TOKEN_HOURS", "6"))
POLL_TIMEOUT_SECONDS = int(os.getenv("DECART_POLL_TIMEOUT_SECONDS", str(12 * 60)))
POLL_INTERVAL_LUCY = float(os.getenv("DECART_POLL_INTERVAL_SECONDS", "4.0"))
POLL_INTERVAL_DEMO = float(os.getenv("DEMO_POLL_INTERVAL_SECONDS", "1.0"))
USER_FACING_FAILURE = "Virtual try-on couldn't be generated right now. Please try again."


def _ext(name: Optional[str]) -> str:
    name = (name or "").lower()
    return name[name.rfind("."):] if "." in name else ""


def _sniff_video(data: bytes) -> bool:
    head = data[:64]
    return b"ftyp" in head or head.startswith(b"\x1a\x45\xdf\xa3") or b"moov" in head or b"mdat" in head or b"wide" in head


def _sniff_image(data: bytes, mime: str) -> bool:
    if mime == "image/png":
        return data.startswith(b"\x89PNG")
    if mime == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return data.startswith(b"\xff\xd8")


def _resolve_mime(upload: UploadFile, table: Dict[str, str], by_ext: Dict[str, str]) -> Optional[str]:
    mime = (upload.content_type or "").split(";")[0].strip().lower()
    if mime in table:
        return "image/jpeg" if mime == "image/jpg" else mime
    return by_ext.get(_ext(upload.filename))


async def _read_video(upload: UploadFile) -> tuple[bytes, str, str]:
    mime = _resolve_mime(upload, VIDEO_TYPES, VIDEO_BY_EXT)
    if not mime:
        raise HTTPException(status_code=415, detail="Unsupported video format. Please upload an MP4, MOV or WebM video.")
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail="The video file is empty. Please choose another video.")
    if len(data) > MAX_VIDEO_BYTES:
        raise HTTPException(status_code=413, detail=f"Video is too large. Please keep it under {MAX_VIDEO_BYTES // (1024 * 1024)} MB (about 5–10 seconds).")
    if not _sniff_video(data):
        raise HTTPException(status_code=415, detail="This file doesn't look like a valid video. Please upload an MP4, MOV or WebM.")
    return data, mime, f"input{VIDEO_TYPES[mime]}"


async def _read_garment(upload: UploadFile) -> tuple[bytes, str, str]:
    mime = _resolve_mime(upload, IMAGE_TYPES, IMAGE_BY_EXT)
    if not mime:
        raise HTTPException(status_code=415, detail="Unsupported image format. Please upload a JPG, PNG or WebP garment image.")
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail="The garment image is empty. Please choose another image.")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail=f"Garment image is too large. Please keep it under {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    if not _sniff_image(data, mime):
        raise HTTPException(status_code=415, detail="This file doesn't look like a valid image. Please upload a JPG, PNG or WebP.")
    return data, mime, f"garment{IMAGE_TYPES[mime]}"


def create_tryon_router(
    db: AsyncIOMotorDatabase,
    current_user: Callable[..., Awaitable[Dict[str, Any]]],
    get_profile: Callable[[str], Awaitable[Optional[Dict[str, Any]]]],
    jwt_secret: str,
) -> APIRouter:
    router = APIRouter(prefix="/tryon", tags=["virtual-try-on"])
    _bucket: Optional[AsyncIOMotorGridFSBucket] = None

    def get_bucket() -> AsyncIOMotorGridFSBucket:
        nonlocal _bucket
        if _bucket is None:
            _bucket = AsyncIOMotorGridFSBucket(db, bucket_name="tryon_media")
        return _bucket

    jobs = db.tryon_jobs

    def now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def media_token(user_id: str, job_id: str) -> str:
        payload = {"sub": user_id, "job": job_id, "kind": "tryon-media", "exp": datetime.now(timezone.utc) + timedelta(hours=MEDIA_TOKEN_HOURS)}
        return jwt.encode(payload, jwt_secret, algorithm="HS256")

    def public(job: Dict[str, Any], request: Request) -> Dict[str, Any]:
        token = media_token(job["user_id"], job["id"])
        base = "/api"  # relative: the app prefixes its configured backend URL
        out = {
            "id": job["id"],
            "status": job["status"],
            "mode": job["mode"],
            "provider": job["provider"],
            "model": job["model"],
            "garment_slot": job.get("garment_slot", "top"),
            "preference": job.get("preference", ""),
            "prompt": job.get("prompt", ""),
            "error": job.get("error"),
            "fallback_reason": job.get("fallback_reason"),
            "progress": job.get("progress"),
            "saved": bool(job.get("saved")),
            "created_at": job["created_at"],
            "updated_at": job.get("updated_at"),
            "garment_url": f"{base}/tryon/{job['id']}/garment?t={token}",
            "video_url": f"{base}/tryon/{job['id']}/video?t={token}" if job["status"] == "completed" and job.get("result_file_id") else None,
        }
        return out

    async def set_job(job_id: str, **fields: Any) -> None:
        fields["updated_at"] = now()
        await jobs.update_one({"id": job_id}, {"$set": fields})

    async def run_generation(job_id: str, provider: TryOnProvider, provider_job_id: str, request: TryOnRequest) -> None:
        deadline = asyncio.get_running_loop().time() + POLL_TIMEOUT_SECONDS
        interval = POLL_INTERVAL_DEMO if isinstance(provider, DemoTryOnProvider) else POLL_INTERVAL_LUCY
        consecutive_errors = 0
        try:
            while True:
                if asyncio.get_running_loop().time() > deadline:
                    await set_job(job_id, status="failed", error="Generation timed out. Please try again with a shorter video.")
                    return
                try:
                    state = await provider.poll(provider_job_id)
                    consecutive_errors = 0
                except ProviderError as exc:
                    consecutive_errors += 1
                    logger.warning("try-on %s poll error (%s/5): %s", job_id, consecutive_errors, exc)
                    if consecutive_errors >= 5:
                        await set_job(job_id, status="failed", error=USER_FACING_FAILURE)
                        return
                    await asyncio.sleep(min(interval * (1.5 ** (consecutive_errors - 1)), 15.0))
                    continue
                if state.status == "completed":
                    data = await provider.fetch_result(provider_job_id, request)
                    result_mime = request.video_mime if isinstance(provider, DemoTryOnProvider) else "video/mp4"
                    file_id = await get_bucket().upload_from_stream(f"{job_id}-result.mp4", data, metadata={"contentType": result_mime, "job_id": job_id, "kind": "result"})
                    await set_job(job_id, status="completed", result_file_id=str(file_id), result_mime=result_mime, completed_at=now(), progress=None)
                    return
                if state.status == "failed":
                    logger.warning("try-on %s failed at provider: %s", job_id, state.error)
                    err_text = state.error if (state.error and len(state.error) < 150 and "Traceback" not in state.error and "http" not in state.error.lower()) else USER_FACING_FAILURE
                    await set_job(job_id, status="failed", error=err_text)
                    return
                await set_job(job_id, status=state.status, progress=state.progress)
                await asyncio.sleep(interval)
        except Exception as exc:  # never leak internals
            logger.exception("try-on %s crashed: %s", job_id, exc.__class__.__name__)
            await set_job(job_id, status="failed", error=USER_FACING_FAILURE)

    @router.get("/config")
    async def config(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
        configured = decart_configured()
        return {
            "configured": configured,
            "mode": "LUCY" if configured else "DEMO",
            "provider": "decart" if configured else "vybe-demo",
            "model": "lucy-2.1" if configured else "demo",
            "limits": {"video_max_mb": MAX_VIDEO_BYTES // (1024 * 1024), "image_max_mb": MAX_IMAGE_BYTES // (1024 * 1024), "video_formats": ["mp4", "mov", "webm"], "image_formats": ["jpg", "jpeg", "png", "webp"]},
            "garment_slots": list(GARMENT_SLOTS.keys()),
        }

    @router.post("", status_code=202)
    async def create(
        request: Request,
        background: BackgroundTasks,
        video: UploadFile = File(...),
        garment: UploadFile = File(...),
        preference: str = Form(""),
        garment_slot: str = Form("top"),
        user: Dict[str, Any] = Depends(current_user),
    ) -> Dict[str, Any]:
        preference = preference.strip()[:400]
        if garment_slot not in GARMENT_SLOTS:
            garment_slot = "top"
        video_bytes, video_mime, video_name = await _read_video(video)
        garment_bytes, garment_mime, garment_name = await _read_garment(garment)
        profile = await get_profile(user["id"]) or {}
        prompt = build_prompt(preference, profile.get("style_note", ""), garment_slot)
        job_id = str(uuid.uuid4())

        video_file_id = await get_bucket().upload_from_stream(f"{job_id}-{video_name}", video_bytes, metadata={"contentType": video_mime, "job_id": job_id, "kind": "source"})
        garment_file_id = await get_bucket().upload_from_stream(f"{job_id}-{garment_name}", garment_bytes, metadata={"contentType": garment_mime, "job_id": job_id, "kind": "garment"})

        tryon_request = TryOnRequest(video_bytes, video_mime, video_name, garment_bytes, garment_mime, garment_name, prompt)
        provider: TryOnProvider = get_provider()
        fallback_reason: Optional[str] = None if decart_configured() else "DECART_API_KEY is not configured on the server"
        try:
            submitted = await provider.submit(tryon_request)
        except ProviderError as exc:
            logger.warning("Lucy 2.1 unavailable, falling back to DEMO MODE: %s", exc)
            fallback_reason = str(exc)
            provider = demo_provider
            submitted = await provider.submit(tryon_request)

        job = {
            "id": job_id,
            "user_id": user["id"],
            "status": "queued",
            "mode": submitted.mode,
            "provider": submitted.provider,
            "model": submitted.model,
            "provider_job_id": submitted.provider_job_id,
            "garment_slot": garment_slot,
            "preference": preference,
            "profile_style_note": profile.get("style_note", ""),
            "prompt": prompt,
            "video_file_id": str(video_file_id),
            "video_mime": video_mime,
            "garment_file_id": str(garment_file_id),
            "garment_mime": garment_mime,
            "result_file_id": None,
            "error": None,
            "fallback_reason": fallback_reason,
            "progress": None,
            "saved": False,
            "created_at": now(),
            "updated_at": now(),
        }
        await jobs.insert_one(job)
        background.add_task(run_generation, job_id, provider, submitted.provider_job_id, tryon_request)
        return public(job, request)

    @router.get("/looks")
    async def looks(request: Request, user: Dict[str, Any] = Depends(current_user)) -> List[Dict[str, Any]]:
        cursor = jobs.find({"user_id": user["id"], "saved": True, "status": "completed"}, {"_id": 0}).sort("created_at", -1).limit(20)
        return [public(job, request) async for job in cursor]

    @router.get("/{job_id}")
    async def status(job_id: str, request: Request, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
        job = await jobs.find_one({"id": job_id, "user_id": user["id"]}, {"_id": 0})
        if not job:
            raise HTTPException(status_code=404, detail="Try-on not found")
        return public(job, request)

    @router.post("/{job_id}/save")
    async def save(job_id: str, request: Request, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
        job = await jobs.find_one({"id": job_id, "user_id": user["id"]}, {"_id": 0})
        if not job:
            raise HTTPException(status_code=404, detail="Try-on not found")
        if job["status"] != "completed":
            raise HTTPException(status_code=409, detail="Wait for the try-on to finish before saving it.")
        await set_job(job_id, saved=True, saved_at=now())
        job["saved"] = True
        return public(job, request)

    async def stream_file(job_id: str, token: str, field: str, mime_field: str, request: Request) -> StreamingResponse:
        try:
            payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="Media link expired") from exc
        if payload.get("kind") != "tryon-media" or payload.get("job") != job_id:
            raise HTTPException(status_code=401, detail="Invalid media link")
        job = await jobs.find_one({"id": job_id, "user_id": payload.get("sub")}, {"_id": 0})
        if not job or not job.get(field):
            raise HTTPException(status_code=404, detail="Media not ready")
        stream = await get_bucket().open_download_stream(ObjectId(job[field]))
        total = stream.length
        mime = job.get(mime_field) or "video/mp4"
        start, end = 0, total - 1
        range_header = request.headers.get("range")
        status_code = 200
        if range_header and range_header.startswith("bytes="):
            spec = range_header[6:].split(",")[0].strip()
            first, _, last = spec.partition("-")
            try:
                start = int(first) if first else max(0, total - int(last))
                end = int(last) if first and last else end
            except ValueError as exc:
                raise HTTPException(status_code=416, detail="Invalid range") from exc
            end = min(end, total - 1)
            if start > end:
                raise HTTPException(status_code=416, detail="Invalid range")
            status_code = 206
        length = end - start + 1
        stream.seek(start)

        async def chunks():
            remaining = length
            while remaining > 0:
                chunk = await stream.read(min(1024 * 512, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

        headers = {"Accept-Ranges": "bytes", "Content-Length": str(length), "Content-Disposition": "inline", "Cache-Control": "private, max-age=3600"}
        if status_code == 206:
            headers["Content-Range"] = f"bytes {start}-{end}/{total}"
        return StreamingResponse(chunks(), status_code=status_code, media_type=mime, headers=headers)

    @router.get("/{job_id}/video")
    async def video(job_id: str, request: Request, t: str = Query(...)) -> StreamingResponse:
        return await stream_file(job_id, t, "result_file_id", "result_mime", request)

    @router.get("/{job_id}/garment")
    async def garment_image(job_id: str, request: Request, t: str = Query(...)) -> StreamingResponse:
        return await stream_file(job_id, t, "garment_file_id", "garment_mime", request)

    return router
