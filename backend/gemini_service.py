"""Google Gemini AI service integration for VYBE.

Replaces third-party LLM proxies with direct Google GenAI SDK (google-genai).
Supports:
  - Text generation (Hairstyle personalization, Fashion recommendations)
  - Multimodal vision (Portrait Appearance & Face analysis)
  - Structured JSON response parsing
  - Safe deterministic DEMO MODE fallback on missing keys, timeouts, or quota errors

Security:
  - GEMINI_API_KEY is read strictly server-side from environment variables.
  - Secrets and stack traces are never logged or exposed to the client.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger("vybe.gemini")

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
DEFAULT_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30.0"))
DEFAULT_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "2"))


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Robust JSON extraction from LLM text responses (handles markdown code blocks and raw JSON)."""
    def _coerce(value: Any) -> Optional[Dict[str, Any]]:
        if isinstance(value, dict):
            return value
        if isinstance(value, list):
            for item in value:
                coerced = _coerce(item)
                if coerced is not None:
                    return coerced
        return None

    if not text:
        return None
    try:
        return _coerce(json.loads(text))
    except json.JSONDecodeError:
        pass
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if match:
        try:
            return _coerce(json.loads(match.group(1)))
        except json.JSONDecodeError:
            pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            return _coerce(json.loads(match.group(0)))
        except json.JSONDecodeError:
            pass
    return None


def detect_image_mime(data: bytes, header_mime: Optional[str] = None) -> str:
    """Detects image MIME type from magic bytes or supplied header."""
    if header_mime and header_mime.startswith("image/"):
        return header_mime
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    return "image/jpeg"


def decode_image_base64(raw: str) -> tuple[bytes, str]:
    """Decodes a base64 string, extracting optional data URI mime type."""
    raw = raw.strip()
    header_mime: Optional[str] = None
    if raw.startswith("data:") and ";base64," in raw:
        header, raw = raw.split(";base64,", 1)
        header_mime = header.replace("data:", "").strip()
    decoded = base64.b64decode(raw)
    mime = detect_image_mime(decoded, header_mime)
    return decoded, mime


DEFAULT_GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")


def generate_fallback_hairstyle_image(
    user_image_bytes: Optional[bytes] = None,
    preference: str = "Long hair wolf cut",
    style_title: str = "Customized Long Wolf Cut",
) -> tuple[bytes, str]:
    """Generates a clean deterministic visual preview matching VYBE dark aesthetic."""
    import io
    from PIL import Image, ImageDraw

    base = None
    if user_image_bytes:
        try:
            base = Image.open(io.BytesIO(user_image_bytes)).convert("RGBA")
            base = base.resize((600, 600), Image.Resampling.LANCZOS)
        except Exception:
            base = None

    if base is None:
        base = Image.new("RGBA", (600, 600), color=(15, 17, 26, 255))
        draw = ImageDraw.Draw(base)
        for r in range(260, 40, -12):
            alpha = int(24 * (1 - r / 260))
            draw.ellipse((300 - r, 300 - r, 300 + r, 300 + r), fill=(129, 140, 248, alpha))

    # Add dark gradient overlay at bottom for styling badge
    overlay = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for y in range(410, 600):
        alpha = int(225 * ((y - 410) / 190))
        d.line([(0, y), (600, y)], fill=(10, 12, 20, alpha))

    # VYBE look badge
    d.rectangle([(24, 470), (576, 576)], outline=(129, 140, 248, 180), width=2)
    d.text((42, 488), f"VYBE AI LOOK: {style_title[:32]}", fill=(255, 255, 255, 255))
    d.text((42, 518), f"Style: {preference[:45]}", fill=(199, 210, 254, 255))
    d.text((42, 544), "Facial identity preserved · Studio preview", fill=(148, 163, 184, 255))

    final = Image.alpha_composite(base, overlay).convert("RGB")
    buf = io.BytesIO()
    final.save(buf, format="JPEG", quality=92)
    return buf.getvalue(), "image/jpeg"


def gemini_configured() -> bool:
    """Returns True if GEMINI_API_KEY is configured in the environment."""
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


class GeminiService:
    """Asynchronous Google Gemini service wrapper using the official google-genai SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = DEFAULT_GEMINI_MODEL,
        image_model: str = DEFAULT_GEMINI_IMAGE_MODEL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ) -> None:
        self._api_key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        self.model = model
        self.image_model = image_model
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self._client: Optional[Any] = None

    def _get_client(self) -> Optional[Any]:
        if not self._api_key:
            return None
        if self._client is None:
            try:
                from google import genai
                self._client = genai.Client(api_key=self._api_key)
            except Exception as exc:
                logger.warning("Failed to initialize Google GenAI Client: %s", exc.__class__.__name__)
                return None
        return self._client

    async def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        image_base64: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Generates structured JSON using Google Gemini with automatic fallback on failure."""
        client = self._get_client()
        if not client:
            return None

        try:
            from google.genai import types

            contents: List[Any] = []
            if image_base64:
                try:
                    img_bytes, mime = decode_image_base64(image_base64)
                    contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
                except Exception as exc:
                    logger.warning("Failed to parse image payload: %s", exc)

            contents.append(prompt)

            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
            )

            for attempt in range(self.max_retries):
                try:
                    response = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=self.model,
                            contents=contents,
                            config=config,
                        ),
                        timeout=self.timeout,
                    )
                    raw_text = response.text or ""
                    parsed = extract_json(raw_text)
                    if parsed is not None:
                        return parsed
                    logger.warning("Gemini response was not valid JSON, raw text length: %d", len(raw_text))
                    return None
                except (asyncio.TimeoutError, TimeoutError):
                    logger.warning("Gemini request timed out on attempt %d/%d", attempt + 1, self.max_retries)
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(1.0 * (attempt + 1))
                        continue
                    return None
                except Exception as exc:
                    err_name = exc.__class__.__name__
                    err_msg = str(exc)
                    if "429" in err_msg or "resource_exhausted" in err_msg.lower():
                        logger.warning("Gemini rate limit / quota hit (attempt %d/%d): %s", attempt + 1, self.max_retries, err_name)
                        if attempt < self.max_retries - 1:
                            await asyncio.sleep(2.0 * (attempt + 1))
                            continue
                    else:
                        logger.warning("Gemini generation error (%s): %s", err_name, err_msg)
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(1.0)
                        continue
                    return None
        except Exception as exc:
            logger.warning("Gemini service encountered unhandled error: %s", exc.__class__.__name__)
            return None

        return None

    async def generate_hairstyle_image(
        self,
        user_image_base64: str,
        preference: str,
        reference_image_base64: Optional[str] = None,
        profile: Optional[Dict[str, Any]] = None,
    ) -> Optional[tuple[bytes, str]]:
        """Generates a visual hairstyle edit on the user's portrait using Google Gemini image models."""
        client = self._get_client()
        if not client:
            logger.warning("Gemini Client unconfigured (missing GEMINI_API_KEY).")
            return None

        try:
            import io
            from google.genai import types

            user_bytes, user_mime = decode_image_base64(user_image_base64)
            contents: List[Any] = [
                types.Part.from_bytes(data=user_bytes, mime_type=user_mime)
            ]

            ref_clause = ""
            if reference_image_base64:
                try:
                    ref_bytes, ref_mime = decode_image_base64(reference_image_base64)
                    contents.append(types.Part.from_bytes(data=ref_bytes, mime_type=ref_mime))
                    ref_clause = (
                        "The second image is strictly an inspiration reference for the haircut style, texture, and volume. "
                        "Do NOT transfer the person's face, skin tone, or identity from the second image.\n"
                    )
                except Exception as exc:
                    logger.warning("Failed to decode reference image payload: %s", exc.__class__.__name__)

            prompt = (
                "Edit this same person's photo to show the requested hairstyle. "
                "Preserve the person's facial identity, facial structure, skin tone, eyes, expression, and overall appearance. "
                "Only change the hairstyle according to the user's request. "
                "The result must be a realistic photo of the same person with the requested hairstyle.\n\n"
                f"Requested hairstyle: \"{preference}\"\n"
                f"{ref_clause}"
                "CRITICAL INSTRUCTIONS:\n"
                "1. PRESERVE FACIAL IDENTITY: Keep the client's exact face, nose, eyes, lips, jawline, skin tone, and expression from the first image.\n"
                "2. APPLY HAIRSTYLE: Replace existing hair with the requested hairstyle, realistically blending with the hairline, crown, and shoulders.\n"
                "3. PHOTOREALISTIC QUALITY: High-resolution studio lighting, natural hair strand textures, and realistic depth."
            )
            contents.append(prompt)

            config = types.GenerateContentConfig(
                response_modalities=["IMAGE"],
            )

            candidate_models = [
                self.image_model,
                "gemini-2.5-flash-image",
                "gemini-3.1-flash-image",
                "gemini-3.1-flash-image-preview",
                "gemini-3.1-flash-lite-image",
                "gemini-3-pro-image",
                "gemini-3-pro-image-preview",
                "nano-banana-pro-preview",
            ]
            seen_models = set()
            models_to_try = [m for m in candidate_models if m and not (m in seen_models or seen_models.add(m))]

            for model_name in models_to_try:
                logger.info("Starting Gemini image generation request with model: %s for preference: '%s'", model_name, preference[:40])
                try:
                    response = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=model_name,
                            contents=contents,
                            config=config,
                        ),
                        timeout=self.timeout * 1.5,
                    )
                    # Extract image bytes from response parts
                    if response and response.parts:
                        for part in response.parts:
                            if hasattr(part, "inline_data") and part.inline_data:
                                data = part.inline_data.data
                                if isinstance(data, str):
                                    data = base64.b64decode(data)
                                mime = part.inline_data.mime_type or "image/jpeg"
                                logger.info("Gemini image generation SUCCEEDED on model: %s (bytes=%d, mime=%s)", model_name, len(data), mime)
                                return data, mime
                            if hasattr(part, "as_image"):
                                pil_img = part.as_image()
                                buf = io.BytesIO()
                                pil_img.save(buf, format="JPEG", quality=95)
                                data = buf.getvalue()
                                logger.info("Gemini image generation SUCCEEDED on model: %s via as_image (bytes=%d)", model_name, len(data))
                                return data, "image/jpeg"
                    logger.warning("Gemini image generation on model: %s returned response without image parts", model_name)
                except Exception as exc:
                    err_msg = str(exc)
                    safe_msg = "RESOURCE_EXHAUSTED / Quota limit reached (free tier has limit 0 for image output)" if "429" in err_msg or "resource_exhausted" in err_msg.lower() else exc.__class__.__name__
                    logger.warning("Gemini image generation FAILED on model: %s (%s): %s", model_name, exc.__class__.__name__, safe_msg)
                    continue

        except Exception as exc:
            logger.warning("generate_hairstyle_image top-level error: %s", exc.__class__.__name__)

        return None



def get_gemini_service() -> GeminiService:
    return GeminiService()


async def run_gemini(
    prompt: str,
    image_base64: Optional[str] = None,
    system_instruction: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """High-level boundary helper for VYBE features. Returns parsed JSON or None (falling back to DEMO)."""
    service = get_gemini_service()
    default_system = (
        "You are VYBE, a safe personal transformation assistant. Return strict JSON only. "
        "Never diagnose medical conditions, prescribe medication, or make absolute appearance claims. "
        "Use observation language and recommend a qualified dermatologist for significant or unclear concerns."
    )
    return await service.generate_json(
        prompt=prompt,
        system_instruction=system_instruction or default_system,
        image_base64=image_base64,
    )


async def run_gemini_look_generation(
    user_image_base64: Optional[str],
    preference: str,
    reference_image_base64: Optional[str] = None,
    profile: Optional[Dict[str, Any]] = None,
) -> tuple[bytes, str, str]:
    """High-level look generation helper. Returns (image_bytes, mime_type, source: 'gemini' | 'demo')."""
    preference_clean = (preference or "Long hair wolf cut").strip()
    style_title = "Customized Long Wolf Cut" if "wolf" in preference_clean.lower() else f"Personalized {preference_clean[:32]}"

    if user_image_base64 and gemini_configured():
        service = get_gemini_service()
        res = await service.generate_hairstyle_image(
            user_image_base64=user_image_base64,
            preference=preference_clean,
            reference_image_base64=reference_image_base64,
            profile=profile,
        )
        if res:
            return res[0], res[1], "gemini"

    # Deterministic fallback image
    user_bytes = None
    if user_image_base64:
        try:
            user_bytes, _ = decode_image_base64(user_image_base64)
        except Exception:
            user_bytes = None

    fallback_bytes, fallback_mime = generate_fallback_hairstyle_image(
        user_image_bytes=user_bytes,
        preference=preference_clean,
        style_title=style_title,
    )
    return fallback_bytes, fallback_mime, "demo"


MEDICAL_SCRUB_PATTERNS = [
    (re.compile(r"\bacne\b", re.IGNORECASE), "visible blemishes"),
    (re.compile(r"\bcomedones?\b", re.IGNORECASE), "visible clogged pores"),
    (re.compile(r"\beczema\b", re.IGNORECASE), "dry skin patches"),
    (re.compile(r"\brosacea\b", re.IGNORECASE), "visible facial redness"),
    (re.compile(r"\bdermatitis\b", re.IGNORECASE), "visible skin sensitivity"),
    (re.compile(r"\bmelasma\b", re.IGNORECASE), "uneven tone appearance"),
    (re.compile(r"\bhyperpigmentation\b", re.IGNORECASE), "uneven tone appearance"),
    (re.compile(r"\bpsoriasis\b", re.IGNORECASE), "flaky surface texture"),
    (re.compile(r"\b(tretinoin|isotretinoin|accutane)\b", re.IGNORECASE), "Gentle Retinol / Bakuchiol"),
    (re.compile(r"\bhydroquinone\b", re.IGNORECASE), "Vitamin C / Niacinamide"),
    (re.compile(r"\b(clindamycin|erythromycin|antibiotic)\b", re.IGNORECASE), "Salicylic Acid / Niacinamide"),
    (re.compile(r"\b(corticosteroids?|steroids?)\b", re.IGNORECASE), "Ceramides & Centella Asiatica"),
    (re.compile(r"\bprescrib(e|ed|ing|tion)\b", re.IGNORECASE), "recommend"),
    (re.compile(r"\bdiagnos(e|ed|ing|is)\b", re.IGNORECASE), "observe"),
]


def scrub_medical_terms(text: str) -> str:
    """Replaces diagnostic or medical prescription terms with non-diagnostic cosmetic observation language."""
    if not text or not isinstance(text, str):
        return ""
    result = text
    for pattern, replacement in MEDICAL_SCRUB_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def demo_skin_analysis(profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Provides high quality deterministic skin analysis when AI key is unavailable or during demo mode."""
    return {
        "skin_profile": {
            "skin_type": "Combination",
            "skin_tone": "Medium",
            "undertone": "Neutral",
            "oiliness": "Moderate (T-zone)",
            "dryness": "Low",
            "visible_texture": "Smooth",
            "redness": "Minimal",
            "pores": "Visible on nose/cheeks",
            "blemish_prone_appearance": "Occasional visible blemishes",
            "uneven_tone": "Mild uneven appearance",
            "confidence": 0.88,
        },
        "visible_concerns": ["Mild oiliness in T-zone", "Visible pores on nose", "Mild uneven appearance"],
        "routine_level": "basic_routine",
        "skin_analysis_status": "routine",
        "professional_review_recommended": False,
        "analysis_notes": "Skin exhibits healthy hydration with slight T-zone shine and balanced barrier characteristics.",
        "care_routine": {
            "am": [
                {"step": "Cleanser", "title": "Gentle Gel Cleanser", "detail": "Cleanse excess overnight sebum without stripping moisture"},
                {"step": "Serum", "title": "Niacinamide 10% Serum", "detail": "Refine visible pores and balance surface shine"},
                {"step": "Moisturizer", "title": "Oil-Free Lightweight Moisturizer", "detail": "Maintain optimal hydration barrier"},
                {"step": "Sunscreen", "title": "SPF 50 PA++++ Sunscreen", "detail": "Broad-spectrum daily protection against UVA/UVB rays"},
            ],
            "pm": [
                {"step": "Cleanser", "title": "Gentle Skin Cleanser", "detail": "Wash away daytime impurities and pollution"},
                {"step": "Treatment", "title": "Salicylic Acid 2% Solution", "detail": "Clarify pore congestion (2-3 nights per week)"},
                {"step": "Moisturizer", "title": "Barrier Nourishing Cream", "detail": "Replenish moisture barrier overnight"},
            ],
        },
    }


def sanitize_skin_analysis(raw: Optional[Dict[str, Any]], profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Sanitizes raw LLM output into a strict non-diagnostic schema compliant with medical safety rules."""
    fallback = demo_skin_analysis(profile)
    if not isinstance(raw, dict):
        return fallback

    raw_sp = raw.get("skin_profile")
    if not isinstance(raw_sp, dict):
        raw_sp = {}

    fallback_sp = fallback["skin_profile"]

    # Skin type normalization
    valid_skin_types = {"combination", "oily", "dry", "normal", "sensitive", "uncertain"}
    detected_st = str(raw_sp.get("skin_type") or fallback_sp["skin_type"]).strip().capitalize()
    if detected_st.lower() not in valid_skin_types:
        detected_st = "Combination"

    # Confidence parsing
    try:
        conf = float(raw_sp.get("confidence", 0.85))
        conf = max(0.1, min(1.0, conf))
    except (ValueError, TypeError):
        conf = 0.85

    # If confidence is very low, mark as uncertain
    if conf < 0.45:
        detected_st = "Uncertain"

    skin_profile = {
        "skin_type": detected_st,
        "skin_tone": scrub_medical_terms(str(raw_sp.get("skin_tone") or fallback_sp["skin_tone"])),
        "undertone": scrub_medical_terms(str(raw_sp.get("undertone") or fallback_sp["undertone"])),
        "oiliness": scrub_medical_terms(str(raw_sp.get("oiliness") or fallback_sp["oiliness"])),
        "dryness": scrub_medical_terms(str(raw_sp.get("dryness") or fallback_sp["dryness"])),
        "visible_texture": scrub_medical_terms(str(raw_sp.get("visible_texture") or fallback_sp["visible_texture"])),
        "redness": scrub_medical_terms(str(raw_sp.get("redness") or fallback_sp["redness"])),
        "pores": scrub_medical_terms(str(raw_sp.get("pores") or fallback_sp["pores"])),
        "blemish_prone_appearance": scrub_medical_terms(str(raw_sp.get("blemish_prone_appearance") or fallback_sp["blemish_prone_appearance"])),
        "uneven_tone": scrub_medical_terms(str(raw_sp.get("uneven_tone") or fallback_sp["uneven_tone"])),
        "confidence": round(conf, 2),
    }

    # Visible concerns scrubbing
    raw_concerns = raw.get("visible_concerns")
    if isinstance(raw_concerns, list):
        concerns = [scrub_medical_terms(str(c)) for c in raw_concerns if c][:5]
    else:
        concerns = fallback["visible_concerns"]
    if not concerns:
        concerns = fallback["visible_concerns"]

    # Routine level: escalate to professional_review if notable redness / severe flushing observed
    routine_level = str(raw.get("routine_level") or "basic_routine").lower().strip()
    if routine_level not in ("basic_routine", "professional_review"):
        if "notable" in skin_profile["redness"].lower() or "severe" in skin_profile["redness"].lower():
            routine_level = "professional_review"
        else:
            routine_level = "basic_routine"

    # Skin analysis decision flow status: routine | professional_review | uncertain
    raw_status = str(raw.get("skin_analysis_status") or "").lower().strip()
    if raw_status in ("routine", "professional_review", "uncertain"):
        skin_analysis_status = raw_status
    elif detected_st.lower() == "uncertain" or conf < 0.50:
        skin_analysis_status = "uncertain"
    elif routine_level == "professional_review" or any(
        kw in skin_profile["redness"].lower() or kw in " ".join(concerns).lower()
        for kw in ("notable", "severe", "persistent redness", "marked irritation", "unclear skin change")
    ):
        skin_analysis_status = "professional_review"
    else:
        skin_analysis_status = "routine"

    professional_review_recommended = (skin_analysis_status == "professional_review")

    if skin_analysis_status == "uncertain":
        skin_profile["skin_type"] = "Uncertain"

    analysis_notes = scrub_medical_terms(str(raw.get("analysis_notes") or fallback["analysis_notes"]))

    # Care routine structure
    raw_care = raw.get("care_routine")
    if not isinstance(raw_care, dict):
        care_routine = fallback["care_routine"]
    else:
        care_routine = {
            "am": [],
            "pm": [],
        }
        for period in ("am", "pm"):
            items = raw_care.get(period)
            if isinstance(items, list) and items:
                for item in items[:4]:
                    if isinstance(item, dict):
                        care_routine[period].append({
                            "step": scrub_medical_terms(str(item.get("step") or "Care")),
                            "title": scrub_medical_terms(str(item.get("title") or "Skincare Step")),
                            "detail": scrub_medical_terms(str(item.get("detail") or "Gentle daily care")),
                        })
                    else:
                        care_routine[period].append({
                            "step": "Care",
                            "title": scrub_medical_terms(str(item)),
                            "detail": "Gentle daily care",
                        })
            else:
                care_routine[period] = fallback["care_routine"][period]

    return {
        "skin_profile": skin_profile,
        "visible_concerns": concerns,
        "routine_level": routine_level,
        "skin_analysis_status": skin_analysis_status,
        "professional_review_recommended": professional_review_recommended,
        "analysis_notes": analysis_notes,
        "care_routine": care_routine,
    }


async def run_skin_intelligence(
    image_base64: Optional[str] = None,
    profile: Optional[Dict[str, Any]] = None,
) -> tuple[Dict[str, Any], str]:
    """Runs structured Google Gemini vision skin analysis with strict safety scrubbing.

    Returns:
        (sanitized_data_dict, mode_string: 'AI' | 'DEMO MODE')
    """
    if not image_base64 or not gemini_configured():
        return demo_skin_analysis(profile), "DEMO MODE"

    system_instruction = (
        "You are VYBE, a safe personal transformation and cosmetic appearance assistant. "
        "Analyze the provided face portrait solely for visible cosmetic characteristics. "
        "CRITICAL SAFETY & MEDICAL RULES:\n"
        "1. STRICT NON-DIAGNOSTIC LANGUAGE: Never diagnose medical skin conditions (do not use terms like acne, eczema, rosacea, dermatitis, melasma, psoriasis). Use cosmetic observations like 'visible blemishes', 'visible redness', 'visible pores', 'uneven tone appearance'.\n"
        "2. NO PRESCRIPTION DRUGS: Never recommend prescription drugs (no Tretinoin, Accutane, Clindamycin, Steroids, Hydroquinone). Recommend only gentle over-the-counter ingredients (Niacinamide, Salicylic Acid, Hyaluronic Acid, Ceramides, Vitamin C, SPF).\n"
        "3. DECISION FLOW & CLASSIFICATION:\n"
        "   - 'routine': Normal/routine cosmetic skin (combination, oily, dry, normal, pores, mild shine). Set routine_level='basic_routine' and skin_analysis_status='routine'.\n"
        "   - 'professional_review': Noticeable/significant visible concern (notable redness, marked irritation, severe dryness, persistent sensitivity). Set routine_level='professional_review' and skin_analysis_status='professional_review'.\n"
        "   - 'uncertain': Dim lighting, blur, low contrast, or unclear face visibility. Set skin_type='Uncertain', confidence < 0.50, and skin_analysis_status='uncertain'.\n"
        "4. Return strictly valid JSON adhering to the requested schema."
    )

    prompt = (
        "Analyze this portrait for cosmetic skin profile and care guidance. Return strict JSON with schema:\n"
        "{\n"
        '  "skin_profile": {\n'
        '    "skin_type": "Combination" | "Oily" | "Dry" | "Normal" | "Sensitive" | "Uncertain",\n'
        '    "skin_tone": "Fair" | "Light" | "Medium" | "Tan" | "Deep" | "Rich" | "Uncertain",\n'
        '    "undertone": "Warm (Golden/Yellow)" | "Cool (Pink/Rosy)" | "Neutral" | "Olive" | "Uncertain",\n'
        '    "oiliness": "High" | "Moderate (T-zone)" | "Low" | "Balanced",\n'
        '    "dryness": "High" | "Moderate" | "Low" | "None",\n'
        '    "visible_texture": "Smooth" | "Mild roughness" | "Visible texture",\n'
        '    "redness": "None" | "Mild visible redness" | "Notable flushing",\n'
        '    "pores": "Minimal" | "Visible on nose/cheeks" | "Enlarged",\n'
        '    "blemish_prone_appearance": "Low" | "Occasional visible blemishes" | "High blemish-prone appearance",\n'
        '    "uneven_tone": "None" | "Mild uneven appearance" | "Notable uneven tone",\n'
        '    "confidence": 0.85\n'
        "  },\n"
        '  "visible_concerns": ["concern 1", "concern 2"],\n'
        '  "routine_level": "basic_routine" | "professional_review",\n'
        '  "skin_analysis_status": "routine" | "professional_review" | "uncertain",\n'
        '  "analysis_notes": "Cosmetic observation summary",\n'
        '  "care_routine": {\n'
        '    "am": [{"step": "Cleanser", "title": "...", "detail": "..."}],\n'
        '    "pm": [{"step": "Cleanser", "title": "...", "detail": "..."}]\n'
        "  }\n"
        "}"
    )

    try:
        service = get_gemini_service()
        raw_result = await service.generate_json(
            prompt=prompt,
            system_instruction=system_instruction,
            image_base64=image_base64,
        )
        if isinstance(raw_result, dict):
            sanitized = sanitize_skin_analysis(raw_result, profile)
            return sanitized, "AI"
        logger.warning("Gemini skin analysis returned non-dict response, falling back to demo mode.")
    except Exception as exc:
        logger.warning("Gemini skin analysis failed: %s", exc)

    return demo_skin_analysis(profile), "DEMO MODE"
