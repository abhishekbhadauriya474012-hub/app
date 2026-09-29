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
        """Generates structured JSON using Google Gemini with automatic fallback across models on failure."""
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

            candidate_models = [
                self.model,
                "gemini-3.1-flash-lite",
                "gemini-3-flash-preview",
                "gemini-flash-lite-latest",
                "gemini-3.8-flash",
            ]
            unique_models: List[str] = []
            seen: set[str] = set()
            for m in candidate_models:
                if m and m not in seen:
                    seen.add(m)
                    unique_models.append(m)

            for model_name in unique_models:
                for attempt in range(self.max_retries):
                    try:
                        response = await asyncio.wait_for(
                            client.aio.models.generate_content(
                                model=model_name,
                                contents=contents,
                                config=config,
                            ),
                            timeout=self.timeout,
                        )
                        raw_text = response.text or ""
                        parsed = extract_json(raw_text)
                        if parsed is not None:
                            return parsed
                        logger.warning("Gemini model %s response was not valid JSON, raw text length: %d", model_name, len(raw_text))
                        break
                    except (asyncio.TimeoutError, TimeoutError):
                        logger.warning("Gemini model %s timed out on attempt %d/%d", model_name, attempt + 1, self.max_retries)
                        if attempt < self.max_retries - 1:
                            await asyncio.sleep(1.0 * (attempt + 1))
                            continue
                        return None
                    except Exception as exc:
                        err_name = exc.__class__.__name__
                        err_msg = str(exc)
                        if "429" in err_msg or "resource_exhausted" in err_msg.lower():
                            logger.warning("Gemini rate limit on %s (attempt %d/%d)", model_name, attempt + 1, self.max_retries)
                            if attempt < self.max_retries - 1:
                                await asyncio.sleep(2.0 * (attempt + 1))
                                continue
                            break
                        elif "503" in err_msg or "unavailable" in err_msg.lower() or "404" in err_msg:
                            logger.warning("Gemini model %s unavailable (%s), trying next model", model_name, err_name)
                            break
                        else:
                            logger.warning("Gemini generation error on %s (%s): %s", model_name, err_name, err_msg)
                            if attempt < self.max_retries - 1:
                                await asyncio.sleep(1.0)
                                continue
                            break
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
    (re.compile(r"\bboard[- ]certified\s+dermatologists?\b", re.IGNORECASE), "qualified dermatologist"),
    (re.compile(r"\bboard[- ]certified\b", re.IGNORECASE), "qualified"),
    (re.compile(r"\bimmediate\s+professional\s+medical\s+evaluation\b", re.IGNORECASE), "evaluation by a qualified dermatologist"),
    (re.compile(r"\bprofessional\s+medical\s+evaluation\b", re.IGNORECASE), "evaluation by a qualified dermatologist"),
    (re.compile(r"\bmedical\s+evaluation\b", re.IGNORECASE), "evaluation by a qualified dermatologist"),
    (re.compile(r"\bclinical\s+evaluation\b", re.IGNORECASE), "evaluation by a qualified dermatologist"),
    (re.compile(r"\bulcer(?:ated|ation|s)?\b", re.IGNORECASE), "prominent visible skin changes"),
    (re.compile(r"\binflammation\b|\binflammatory\b", re.IGNORECASE), "visible irritation"),
    (re.compile(r"\blesions?\b", re.IGNORECASE), "visible skin changes"),
    (re.compile(r"\btissue\s+irregularity\b", re.IGNORECASE), "visible texture irregularity"),
    (re.compile(r"\b(?:eyelid\s+and\s+)?periocular(?:\s+involvement)?\b", re.IGNORECASE), "visible changes around eye area"),
    (re.compile(r"\bperiocular\b|\bocular\b", re.IGNORECASE), "eye area"),
    (re.compile(r"\bacne\b", re.IGNORECASE), "visible blemishes"),
    (re.compile(r"\bcomedones?\b", re.IGNORECASE), "visible clogged pores"),
    (re.compile(r"\beczema\b", re.IGNORECASE), "dry skin patches"),
    (re.compile(r"\brosacea\b", re.IGNORECASE), "visible facial redness"),
    (re.compile(r"\bdermatitis\b", re.IGNORECASE), "visible skin sensitivity"),
    (re.compile(r"\bmelasma\b", re.IGNORECASE), "uneven tone appearance"),
    (re.compile(r"\bhyperpigmentation\b", re.IGNORECASE), "uneven tone appearance"),
    (re.compile(r"\bpsoriasis\b", re.IGNORECASE), "flaky surface texture"),
    (re.compile(r"\bmelanoma\b", re.IGNORECASE), "pigmented skin changes"),
    (re.compile(r"\b(infection|infectious)\b", re.IGNORECASE), "visible irritation"),
    (re.compile(r"\b(fungal|fungus)\b", re.IGNORECASE), "visible surface changes"),
    (re.compile(r"\bbacterial\b", re.IGNORECASE), "visible blemishes"),
    (re.compile(r"\b(carcinoma|cancer)\b", re.IGNORECASE), "unusual skin changes"),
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
        "visible_concern_severity": "mild",
        "routine_level": "basic_routine",
        "skin_analysis_status": "routine",
        "professional_review_recommended": False,
        "professional_review_reason": "",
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
    """Sanitizes raw LLM output into a strict non-diagnostic schema compliant with medical safety rules.

    Execution Pipeline:
    1. Extract raw vision observations and structured signals.
    2. Perform non-diagnostic severity & escalation evaluation on raw input.
    3. Make definitive professional_review vs routine decision.
    4. Apply medical/clinical scrubbing to produce safe user-facing copy.
    """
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

    # STEP 1: Extract RAW fields (before any sanitization/stripping)
    raw_texture = str(raw_sp.get("visible_texture") or fallback_sp["visible_texture"])
    raw_redness = str(raw_sp.get("redness") or fallback_sp["redness"])
    raw_blemish = str(raw_sp.get("blemish_prone_appearance") or fallback_sp["blemish_prone_appearance"])
    raw_uneven = str(raw_sp.get("uneven_tone") or fallback_sp["uneven_tone"])
    raw_dryness = str(raw_sp.get("dryness") or fallback_sp["dryness"])
    raw_oiliness = str(raw_sp.get("oiliness") or fallback_sp["oiliness"])
    raw_pores = str(raw_sp.get("pores") or fallback_sp["pores"])

    raw_concerns_list = raw.get("visible_concerns")
    if isinstance(raw_concerns_list, list) and raw_concerns_list:
        raw_concerns = [str(c) for c in raw_concerns_list if c]
    else:
        raw_concerns = fallback["visible_concerns"]

    raw_notes = str(raw.get("analysis_notes") or fallback["analysis_notes"])
    raw_review_reason = str(raw.get("professional_review_reason") or "").strip()

    raw_severity = str(raw.get("visible_concern_severity") or "").lower().strip()
    if raw_severity not in ("none", "mild", "moderate", "significant", "uncertain"):
        raw_severity = ""

    raw_status = str(raw.get("skin_analysis_status") or "").lower().strip()
    raw_routine_level = str(raw.get("routine_level") or "").lower().strip()
    raw_review_rec = raw.get("professional_review_recommended")

    # STEP 2: Aggregate RAW observations corpus for escalation evaluation
    all_raw_text = " ".join([
        raw_texture,
        raw_redness,
        raw_blemish,
        raw_uneven,
        raw_dryness,
        raw_oiliness,
        raw_pores,
        raw_notes,
        raw_review_reason,
    ] + raw_concerns).lower()

    # Generalized high-severity observational signals (evaluated on raw AI observations)
    significant_concern_patterns = [
        r"\bcrusted\b",
        r"\bcrusting\b",
        r"\bulcer(?:ated|ation|s)?\b",
        r"\blesions?\b",
        r"\binflammation\b|\binflammatory\b",
        r"\b(?:severe|marked|pronounced|intense|substantial|prominent|extensive)\b",
        r"\b(?:tissue|skin)\s+(?:damage|irregularity)\b",
        r"\b(?:periocular|eyelid|ocular)\b",
        r"\b(?:medical|professional|dermatologist|immediate|clinical)\s+evaluation\b",
        r"\bboard[- ]certified\b",
        r"\b(?:bleeding|oozing|blister|blisters|pustule|pustules|nodule|nodules|plaque|plaques)\b",
        r"\b(?:persistent\s+redness|notable\s+flushing|severe\s+flushing|intense\s+flushing)\b",
        r"\b(?:blotchy\s+pigmentation|extensive\s+discoloration|severe\s+discoloration)\b",
        r"\birregular\s+with\s+prominent\b|\btexture\s+abnormalities\b",
        r"\b(?:infection|infections|eczema|rosacea|psoriasis|dermatitis|melanoma|carcinoma|cancer|fungal|bacterial)\b",
    ]

    has_significant_pattern = any(
        re.search(pat, all_raw_text, re.IGNORECASE) for pat in significant_concern_patterns
    )

    # STEP 3: Escalation Decision
    if detected_st.lower() == "uncertain" or conf < 0.50 or raw_status == "uncertain" or raw_severity == "uncertain":
        skin_analysis_status = "uncertain"
        routine_level = "basic_routine"
        professional_review_recommended = False
        visible_concern_severity = "uncertain"
        skin_type = "Uncertain"
    elif (
        has_significant_pattern
        or raw_severity == "significant"
        or raw_review_rec is True
        or raw_status == "professional_review"
        or raw_routine_level == "professional_review"
    ):
        skin_analysis_status = "professional_review"
        routine_level = "professional_review"
        professional_review_recommended = True
        visible_concern_severity = "significant"
        skin_type = detected_st
    else:
        skin_analysis_status = "routine"
        routine_level = "basic_routine"
        professional_review_recommended = False
        visible_concern_severity = raw_severity if raw_severity in ("none", "mild", "moderate") else "mild"
        skin_type = detected_st

    # STEP 4: Safe Non-Diagnostic User-Facing Sanitization
    skin_profile = {
        "skin_type": skin_type,
        "skin_tone": scrub_medical_terms(str(raw_sp.get("skin_tone") or fallback_sp["skin_tone"])),
        "undertone": scrub_medical_terms(str(raw_sp.get("undertone") or fallback_sp["undertone"])),
        "oiliness": scrub_medical_terms(raw_oiliness),
        "dryness": scrub_medical_terms(raw_dryness),
        "visible_texture": scrub_medical_terms(raw_texture),
        "redness": scrub_medical_terms(raw_redness),
        "pores": scrub_medical_terms(raw_pores),
        "blemish_prone_appearance": scrub_medical_terms(raw_blemish),
        "uneven_tone": scrub_medical_terms(raw_uneven),
        "confidence": round(conf, 2),
    }

    sanitized_concerns = [scrub_medical_terms(c) for c in raw_concerns][:5]

    if skin_analysis_status == "professional_review":
        analysis_notes = "VYBE noticed significant visible skin changes that may benefit from evaluation by a qualified dermatologist."
        final_review_reason = "Significant visible skin changes observed that may benefit from evaluation by a qualified dermatologist."
    else:
        analysis_notes = scrub_medical_terms(raw_notes)
        final_review_reason = ""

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
        "visible_concerns": sanitized_concerns,
        "visible_concern_severity": visible_concern_severity,
        "routine_level": routine_level,
        "skin_analysis_status": skin_analysis_status,
        "professional_review_recommended": professional_review_recommended,
        "professional_review_reason": final_review_reason,
        "analysis_notes": analysis_notes,
        "care_routine": care_routine,
    }


async def run_skin_intelligence(
    image_base64: Optional[str] = None,
    profile: Optional[Dict[str, Any]] = None,
    is_demo_requested: bool = False,
) -> tuple[Dict[str, Any], str]:
    """Runs structured Google Gemini vision skin analysis with strict safety scrubbing.

    Returns:
        (sanitized_data_dict, analysis_mode: 'ai' | 'demo' | 'error')
    """
    if is_demo_requested or not image_base64:
        return demo_skin_analysis(profile), "demo"

    if not gemini_configured():
        return demo_skin_analysis(profile), "demo"

    system_instruction = (
        "You are VYBE, a safe personal transformation and cosmetic appearance assistant. "
        "Analyze the provided face portrait photograph solely for visible cosmetic characteristics. "
        "CRITICAL SAFETY & MEDICAL RULES:\n"
        "1. STRICT NON-DIAGNOSTIC LANGUAGE: Never diagnose medical skin conditions (do not use terms like acne, eczema, rosacea, dermatitis, melasma, psoriasis, melanoma, infection, fungal, carcinoma, ulcer). Use objective cosmetic observations like 'visible blemishes', 'visible redness', 'visible pores', 'uneven tone appearance', 'noticeable discoloration', 'prominent crusted visible skin changes', 'visible texture irregularity'. Never use 'board-certified'. Use 'qualified dermatologist'.\n"
        "2. NO PRESCRIPTION DRUGS: Never recommend prescription drugs (no Tretinoin, Accutane, Clindamycin, Steroids, Hydroquinone). Recommend only gentle over-the-counter ingredients (Niacinamide, Salicylic Acid, Hyaluronic Acid, Ceramides, Vitamin C, SPF).\n"
        "3. THREE DECISION STATES & SEVERITY (skin_analysis_status):\n"
        "   - 'routine': Normal/routine cosmetic skin (combination, oily, dry, normal, visible pores, mild shine, smooth or mild surface texture). Set visible_concern_severity='none' or 'mild', routine_level='basic_routine', professional_review_recommended=false, and skin_analysis_status='routine'.\n"
        "   - 'professional_review': Significant, unusual, or marked visible concerns (e.g. prominent crusted visible skin changes, substantial visible skin changes, marked irritation, pronounced redness/flushing, extensive visible discoloration / blotchy pigmentation, visible texture abnormalities, periocular/eye area visible changes). Set visible_concern_severity='significant', routine_level='professional_review', professional_review_recommended=true, and skin_analysis_status='professional_review'.\n"
        "   - 'uncertain': Dim lighting, extreme blur, low contrast, non-face imagery, or unclear face visibility. Set visible_concern_severity='uncertain', skin_type='Uncertain', confidence < 0.50, professional_review_recommended=false, and skin_analysis_status='uncertain'.\n"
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
        '    "visible_texture": "Smooth" | "Mild roughness" | "Visible texture" | "Irregular with prominent crusted visible skin changes",\n'
        '    "redness": "None" | "Mild visible redness" | "Notable flushing" | "Pronounced redness",\n'
        '    "pores": "Minimal" | "Visible on nose/cheeks" | "Enlarged",\n'
        '    "blemish_prone_appearance": "Low" | "Occasional visible blemishes" | "High blemish-prone appearance" | "Substantial visible skin changes",\n'
        '    "uneven_tone": "None" | "Mild uneven appearance" | "Notable uneven tone" | "Extensive visible discoloration",\n'
        '    "confidence": 0.85\n'
        "  },\n"
        '  "visible_concerns": ["concern 1", "concern 2"],\n'
        '  "visible_concern_severity": "none" | "mild" | "moderate" | "significant" | "uncertain",\n'
        '  "professional_review_recommended": false,\n'
        '  "professional_review_reason": "Optional brief non-diagnostic reason if professional review is recommended",\n'
        '  "routine_level": "basic_routine" | "professional_review",\n'
        '  "skin_analysis_status": "routine" | "professional_review" | "uncertain",\n'
        '  "analysis_notes": "Cosmetic observation summary",\n'
        '  "care_routine": {\n'
        '    "am": [{"step": "Cleanser", "title": "...", "detail": "..."}],\n'
        '    "pm": [{"step": "Cleanser", "title": "...", "detail": "..."}]\n'
        "  },\n"
        '  "face_shape": "Oval" | "Round" | "Square" | "Heart" | "Diamond" | "Oblong",\n'
        '  "hair_texture": "Straight" | "Wavy" | "Curly" | "Coily",\n'
        '  "hair_thickness": "Fine" | "Medium" | "Thick",\n'
        '  "hair_length": "Short" | "Medium" | "Long"\n'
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
            for k in ("face_shape", "hair_texture", "hair_thickness", "hair_length"):
                if k in raw_result:
                    sanitized[k] = raw_result[k]
            return sanitized, "ai"
        logger.warning("Gemini skin analysis failed to return parsed JSON.")
    except Exception as exc:
        logger.warning("Gemini skin analysis error: %s", exc)

    return {}, "error"
