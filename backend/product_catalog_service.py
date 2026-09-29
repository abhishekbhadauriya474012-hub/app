"""Skincare Product Catalog and Multi-Factor Matching Engine for VYBE.

CRITICAL ARCHITECTURE RULES:
1. Gemini analyzes face vision signals (skin type, undertone, visible concerns, routine level).
2. The product catalog is static/database backed. Gemini NEVER invents product names, prices, or links.
3. Matching engine enforces hard ingredient filters (e.g. avoided ingredients, fragrance-free).
4. Affiliate status MUST NOT influence product ranking score (Affiliate Neutrality).
5. Generates transparent, personalized "Why VYBE recommends this" rationale for each item.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from affiliate_service import resolve_product_link

logger = logging.getLogger("vybe.catalog")

PRODUCTS_FILE = Path(__file__).parent / "data" / "products.json"


class ProductCatalogService:
    """In-memory loaded skincare catalog and deterministic multi-factor recommendation engine."""

    def __init__(self, catalog_path: Optional[Path] = None) -> None:
        self.catalog_path = catalog_path or PRODUCTS_FILE
        self._products: List[Dict[str, Any]] = []
        self._products_by_id: Dict[str, Dict[str, Any]] = {}
        self.load_catalog()

    def load_catalog(self) -> None:
        """Loads and indexes the product catalog from JSON."""
        if not self.catalog_path.exists():
            logger.warning("Product catalog file not found at %s", self.catalog_path)
            self._products = []
            self._products_by_id = {}
            return

        try:
            with open(self.catalog_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                self._products = data
                self._products_by_id = {str(p.get("id")): p for p in data if p.get("id")}
                logger.info("Loaded %d products into VYBE Skincare Catalog.", len(self._products))
            else:
                logger.error("Catalog JSON root must be an array.")
        except Exception as exc:
            logger.error("Failed to load product catalog: %s", exc)

    def get_all_products(self) -> List[Dict[str, Any]]:
        return list(self._products)

    def get_product_by_id(self, product_id: str) -> Optional[Dict[str, Any]]:
        product = self._products_by_id.get(product_id)
        if not product:
            return None
        enriched = dict(product)
        enriched["link_details"] = resolve_product_link(product)
        return enriched

    def _normalize_concern_key(self, raw: str) -> str:
        s = raw.lower().strip()
        if "oil" in s or "sebum" in s or "shine" in s:
            return "oiliness"
        if "pore" in s:
            return "visible_pores"
        if "blemish" in s or "breakout" in s or "spot" in s or "bump" in s:
            return "blemish_prone_appearance"
        if "dry" in s or "flake" in s or "tight" in s or "dehydrat" in s:
            return "dryness"
        if "red" in s or "flush" in s or "calm" in s or "irritat" in s:
            return "visible_redness"
        if "tone" in s or "pigment" in s or "dark" in s or "discolor" in s or "dull" in s:
            return "uneven_tone"
        if "texture" in s or "rough" in s or "smooth" in s:
            return "visible_texture"
        return s

    def _generate_why_recommended(
        self,
        product: Dict[str, Any],
        skin_type: str,
        matched_concerns: List[str],
    ) -> str:
        brand = product.get("brand", "")
        name = product.get("name", "")
        category = product.get("category", "formula")
        ingredients = ", ".join(product.get("key_ingredients", [])[:2])

        concern_phrases = {
            "oiliness": "balance excess surface shine",
            "visible_pores": "refine the look of enlarged pores",
            "blemish_prone_appearance": "clarify blemish-prone areas",
            "dryness": "restore deep hydration and soothe tight areas",
            "visible_redness": "calm visible redness and comfort sensitivity",
            "visible_texture": "smooth rough skin texture",
            "uneven_tone": "enhance visible radiance and clarify tone",
        }

        action_phrases = [concern_phrases[c] for c in matched_concerns if c in concern_phrases]
        if action_phrases:
            target_text = " and ".join(action_phrases[:2])
            return f"Formulated with {ingredients} to {target_text} for your {skin_type.lower()} skin."

        if ingredients:
            return f"Selected for {skin_type.lower()} skin, powered by {ingredients} for lightweight daily care."

        return f"A proven gentle {category} tailored to keep {skin_type.lower()} skin balanced and protected."

    def match_products(
        self,
        skin_profile: Dict[str, Any],
        visible_concerns: Optional[List[str]] = None,
        preferences: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Multi-factor matching engine returning curated, non-hallucinated products.

        Rules:
        - Filters out avoided ingredients and fragranced products if fragrance-free requested.
        - Scores products on skin type, concern overlap, budget tier, and preferred brands.
        - Respects routine complexity (minimal=3, balanced=4, advanced=5).
        - NEVER applies score boost for affiliate status.
        """
        if not self._products:
            self.load_catalog()

        prefs = preferences or {}
        budget_tier = (prefs.get("budget") or "any").lower()
        fragrance_pref = (prefs.get("fragrance_preference") or "no_preference").lower()
        routine_complexity = (prefs.get("routine_complexity") or "balanced").lower()
        preferred_brands = [b.lower().strip() for b in prefs.get("preferred_brands", []) if isinstance(b, str)]
        avoided_ingredients = [a.lower().strip() for a in prefs.get("avoided_ingredients", []) if isinstance(a, str)]

        detected_skin_type = str(skin_profile.get("skin_type") or "combination").lower().strip()
        if "oily" in detected_skin_type:
            target_skin_type = "oily"
        elif "dry" in detected_skin_type:
            target_skin_type = "dry"
        elif "normal" in detected_skin_type:
            target_skin_type = "normal"
        elif "sensitive" in detected_skin_type:
            target_skin_type = "sensitive"
        elif "combination" in detected_skin_type:
            target_skin_type = "combination"
        else:
            target_skin_type = "combination"

        # Normalize concerns
        raw_concerns = visible_concerns or []
        normalized_concerns: Set[str] = set()
        for c in raw_concerns:
            norm = self._normalize_concern_key(str(c))
            if norm:
                normalized_concerns.add(norm)

        # Filter and score candidates
        scored_by_category: Dict[str, List[tuple[float, Dict[str, Any], List[str]]]] = {
            "cleanser": [],
            "moisturizer": [],
            "sunscreen": [],
            "serum": [],
            "treatment": [],
        }

        for prod in self._products:
            cat = str(prod.get("category", "")).lower()
            if cat not in scored_by_category:
                continue

            # Hard Filter: Fragrance
            if fragrance_pref == "fragrance_free" and not prod.get("fragrance_free", True):
                continue

            # Hard Filter: Avoided Ingredients
            all_ing_str = " ".join(prod.get("key_ingredients", []) + prod.get("all_ingredients_snippet", [])).lower()
            if any(avoided in all_ing_str for avoided in avoided_ingredients if avoided):
                continue

            # Scoring
            score = 0.0
            prod_types = [t.lower() for t in prod.get("skin_types", [])]
            if target_skin_type in prod_types:
                score += 3.5
            elif "normal" in prod_types or "combination" in prod_types:
                score += 1.5

            # Concern match
            prod_concerns = [c.lower() for c in prod.get("concerns_targeted", [])]
            matched_c = [c for c in normalized_concerns if c in prod_concerns]
            score += len(matched_c) * 2.5

            # Budget match
            prod_tier = str(prod.get("price_tier", "")).lower()
            if budget_tier == "budget":
                score += 3.0 if prod_tier == "budget" else (1.5 if prod_tier == "mid_range" else 0.0)
            elif budget_tier == "mid_range":
                score += 3.0 if prod_tier == "mid_range" else (2.0 if prod_tier == "budget" else 1.0)
            elif budget_tier == "premium":
                score += 3.0 if prod_tier == "premium" else 1.5
            else:
                score += 1.5  # Any budget

            # Preferred brand boost
            prod_brand = str(prod.get("brand", "")).lower().strip()
            if any(pb in prod_brand or prod_brand in pb for pb in preferred_brands):
                score += 2.0

            # Fragrance-free bonus
            if prod.get("fragrance_free", True):
                score += 0.5

            # NOTE: Affiliate status is strictly EXCLUDED from score (AFFILIATE NEUTRALITY).

            scored_by_category[cat].append((score, prod, matched_c))

        # Sort each category by score descending
        for cat in scored_by_category:
            scored_by_category[cat].sort(key=lambda x: x[0], reverse=True)

        # Select products based on routine complexity
        categories_to_pick: List[str] = ["cleanser", "moisturizer", "sunscreen"]
        if routine_complexity in ("balanced", "advanced"):
            categories_to_pick.append("serum")
        if routine_complexity == "advanced":
            categories_to_pick.append("treatment")

        selected: List[Dict[str, Any]] = []
        for cat in categories_to_pick:
            candidates = scored_by_category.get(cat, [])
            if candidates:
                score, best_prod, matched_c = candidates[0]
                item = dict(best_prod)
                item["match_score"] = round(score, 1)
                item["why_recommended"] = self._generate_why_recommended(best_prod, target_skin_type, matched_c)
                item["link_details"] = resolve_product_link(best_prod)
                selected.append(item)

        return selected


_catalog_service_instance: Optional[ProductCatalogService] = None


def get_product_catalog_service() -> ProductCatalogService:
    global _catalog_service_instance
    if _catalog_service_instance is None:
        _catalog_service_instance = ProductCatalogService()
    return _catalog_service_instance
