"""Affiliate link resolution and compliance service for VYBE Skincare Intelligence.

COMPLIANCE & NEUTRALITY RULES:
1. VYBE recommendations are selected strictly based on skin profile suitability and user preferences.
2. The presence of an affiliate link or commission agreement NEVER inflates or modifies product ranking or suitability scores.
3. Every affiliate recommendation displays an explicit, transparent disclosure banner.
4. If an affiliate link is unavailable, the direct brand/retailer purchase URL is used seamlessly.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

logger = logging.getLogger("vybe.affiliate")

AFFILIATE_DISCLOSURE = (
    "VYBE may earn a commission on qualifying purchases made through affiliate links at no extra cost to you. "
    "Product recommendations are selected solely on skin profile suitability."
)

SAFE_URL_PATTERN = re.compile(
    r"^https://[a-zA-Z0-9\-\._~:/\?#\[\]@!$&'\(\)\*\+,;=%]+$",
    re.IGNORECASE,
)


def validate_affiliate_link(url: Optional[str]) -> bool:
    """Validates that a URL is a secure HTTPS link conforming to standard web patterns."""
    if not url or not isinstance(url, str):
        return False
    url = url.strip()
    return bool(SAFE_URL_PATTERN.match(url))


def resolve_product_link(product: Dict[str, Any]) -> Dict[str, Any]:
    """Resolves the actionable link for a product with full transparency metadata.

    Returns:
        {
            "url": str (safe purchase/affiliate link),
            "original_url": str (direct brand link),
            "is_affiliate": bool,
            "partner": Optional[str],
            "disclosure": str
        }
    """
    purchase_url = str(product.get("purchase_url") or "").strip()
    affiliate_url = str(product.get("affiliate_url") or "").strip()
    partner = product.get("affiliate_partner")

    is_affiliate = False
    chosen_url = purchase_url

    if affiliate_url and validate_affiliate_link(affiliate_url):
        chosen_url = affiliate_url
        is_affiliate = True
    elif purchase_url and validate_affiliate_link(purchase_url):
        chosen_url = purchase_url
    else:
        chosen_url = "https://beminimalist.co"  # Safe generic fallback

    return {
        "url": chosen_url,
        "original_url": purchase_url or chosen_url,
        "is_affiliate": is_affiliate,
        "partner": partner if is_affiliate else None,
        "disclosure": AFFILIATE_DISCLOSURE,
    }
