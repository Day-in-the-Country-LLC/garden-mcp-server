"""Plant identification and enrichment tools.

Implements a Plant.id client for plant identification and an enrichment helper
that fetches additional information from iNaturalist and Wikipedia for the top
scientific names.

Security: Plant.id requires an API key. Provide it via the environment
variable `GARDEN_PLANT_ID_API_KEY` (e.g., in a local .env or Cloud Run Secret).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx

PLANT_ID_ENDPOINT = "https://api.plant.id/v3/identify"
INAT_TAXA_ENDPOINT = "https://api.inaturalist.org/v1/taxa"
WIKI_SUMMARY_ENDPOINT = "https://en.wikipedia.org/api/rest_v1/page/summary/"


def _get_api_key() -> str:
    key = os.getenv("GARDEN_PLANT_ID_API_KEY")
    if not key:
        raise RuntimeError(
            "GARDEN_PLANT_ID_API_KEY is not set. Set it in your environment or .env."
        )
    return key


def _normalize_base64(img_b64: str, content_type: str | None) -> str:
    """Ensure the image base64 is properly formatted for Plant.id.

    If `img_b64` already includes a data URL prefix, return as-is. Otherwise,
    if a `content_type` is provided (e.g., "image/jpeg"), add a prefix. If not
    provided, return the raw base64 as Plant.id accepts it as well.
    """

    prefix = "data:"
    if img_b64.strip().startswith(prefix):
        return img_b64.strip()
    if content_type:
        return f"data:{content_type};base64,{img_b64.strip()}"
    return img_b64.strip()


@dataclass(frozen=True)
class PlantIdClient:
    """Minimal client for the Plant.id identify endpoint."""

    api_key: str
    client: httpx.Client

    @classmethod
    def from_env(cls) -> PlantIdClient:
        return cls(api_key=_get_api_key(), client=httpx.Client(timeout=30.0))

    def identify(
        self,
        *,
        image_urls: list[str] | None = None,
        images_base64: list[str] | None = None,
        top_n: int = 3,
        details: list[str] | None = None,
    ) -> dict[str, Any]:
        """Call Plant.id identify API with either URLs or base64 images.

        Args:
            image_urls: List of HTTPS URLs.
            images_base64: List of base64 data URLs or raw base64 strings.
            top_n: Number of candidates to return.
            details: Additional details to request per candidate.
        """

        if not image_urls and not images_base64:
            raise ValueError("Provide at least one image via image_url or image_base64.")

        payload: dict[str, Any] = {
            "images": [],
            "organs": ["auto"],  # let API infer; callers can extend later
            "similar_images": True,
            "modifiers": ["crops_fast", "similar_images"],
            "plant_details": {
                "include": details
                or [
                    "common_names",
                    "url",
                    "name_authority",
                    "wiki_description",
                    "taxonomy",
                    "synonyms",
                    "edible_parts",
                ],
            },
            "plant_language": "en",
            "plant_prediction_score_threshold": 0.0,
            "plant_top_n": max(1, min(int(top_n), 10)),
        }

        if image_urls:
            payload["images"].extend(image_urls)
        if images_base64:
            payload["images"].extend(images_base64)

        headers = {
            "Content-Type": "application/json",
            "Api-Key": self.api_key,
        }
        resp = self.client.post(PLANT_ID_ENDPOINT, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()


def identify_plant(
    *,
    image_url: str | None = None,
    image_base64: str | None = None,
    content_type: str | None = None,
    top_n: int = 3,
    plant_id_api_key: str | None = None,
) -> dict[str, Any]:
    """Identify a plant from an image using Plant.id.

    Exactly one of `image_url` or `image_base64` must be provided.

    Returns a simplified structure with the top candidates.
    """

    if bool(image_url) == bool(image_base64):
        raise ValueError("Provide exactly one of image_url or image_base64.")

    # Prefer per-request key to support BYOK; fall back to env if provided.
    if plant_id_api_key:
        client = PlantIdClient(api_key=plant_id_api_key, client=httpx.Client(timeout=30.0))
    else:
        client = PlantIdClient.from_env()
    images_b64: list[str] | None = None
    urls: list[str] | None = None

    if image_base64 is not None:
        images_b64 = [_normalize_base64(image_base64, content_type)]
    if image_url is not None:
        urls = [image_url]

    raw = client.identify(
        image_urls=urls,
        images_base64=images_b64,
        top_n=top_n,
    )

    # Normalize results: Plant.id typically returns `suggestions`.
    suggestions = raw.get("suggestions") or []
    out: list[dict[str, Any]] = []
    for s in suggestions:
        plant = s.get("plant_details") or {}
        out.append(
            {
                "scientific_name": plant.get("scientific_name") or s.get("name"),
                "common_names": plant.get("common_names") or [],
                "probability": s.get("probability"),
                "wiki_description": (plant.get("wiki_description") or {}).get("value"),
                "taxonomy": plant.get("taxonomy") or {},
                "synonyms": plant.get("synonyms") or [],
                "url": plant.get("url"),
                "similar_images": s.get("similar_images") or [],
            }
        )

    return {"candidates": out}


def choose_plant_id_key(
    passed_key: str | None,
    env_key: str | None,
    required_scope: str | None,
    caller_scopes: list[str] | None,
) -> str:
    """Choose which Plant.id API key to use under BYOK policy.

    Rules:
    - If the caller passes a key, always use it (BYOK).
    - Else, if the server has an env key:
        - If no required scope is configured, allow using env key.
        - If required scope is set, require the caller to have that scope.
    - Else, error: a key is required.
    """

    if passed_key:
        return passed_key

    if env_key:
        if not required_scope:
            return env_key
        scopes = caller_scopes or []
        if required_scope in scopes:
            return env_key
        raise PermissionError(
            "Authentication with required scope is needed or pass 'plant_id_api_key'."
        )

    raise ValueError("'plant_id_api_key' is required for this deployment.")


def enrich_plants(scientific_names: list[str], max_results: int = 3) -> list[dict[str, Any]]:
    """Enrich plant info via iNaturalist and Wikipedia.

    For each scientific name, attempts to fetch:
    - iNaturalist taxon info (rank, preferred common name, photo, wiki link)
    - Wikipedia summary (fallback or augment)
    """

    max_results = max(1, min(int(max_results), 10))
    names = [n for n in scientific_names if n and n.strip()]

    out: list[dict[str, Any]] = []
    with httpx.Client(timeout=15.0) as client:
        for name in names[:max_results]:
            item: dict[str, Any] = {"scientific_name": name}

            # iNaturalist lookup
            try:
                resp = client.get(INAT_TAXA_ENDPOINT, params={"q": name, "per_page": 1})
                resp.raise_for_status()
                results = (resp.json() or {}).get("results") or []
                if results:
                    taxon = results[0]
                    item["inat"] = {
                        "taxon_id": taxon.get("id"),
                        "rank": taxon.get("rank"),
                        "preferred_common_name": taxon.get("preferred_common_name"),
                        "iconic_taxon_name": taxon.get("iconic_taxon_name"),
                        "wikipedia_url": taxon.get("wikipedia_url"),
                        "default_photo": (taxon.get("default_photo") or {}).get("medium_url"),
                    }
            except Exception:
                # Non-fatal; continue with Wikipedia only
                item["inat"] = None

            # Wikipedia summary: prefer the scientific name page
            try:
                title = name.replace(" ", "_")
                wresp = client.get(WIKI_SUMMARY_ENDPOINT + title)
                if wresp.status_code == 200:
                    wj = wresp.json()
                    item["wikipedia"] = {
                        "title": wj.get("title"),
                        "extract": wj.get("extract"),
                        "content_urls": (wj.get("content_urls") or {}).get("desktop", {}),
                        "originalimage": (wj.get("originalimage") or {}).get("source"),
                    }
                else:
                    item["wikipedia"] = None
            except Exception:
                item["wikipedia"] = None

            out.append(item)

    return out
