from __future__ import annotations

import base64

import httpx
import pytest
import respx

from garden_mcp_server.tools.plant_id import (
    INAT_TAXA_ENDPOINT,
    PLANT_ID_ENDPOINT,
    WIKI_SUMMARY_ENDPOINT,
    enrich_plants,
    identify_plant,
)


@respx.mock
def test_identify_plant_with_image_url(monkeypatch: pytest.MonkeyPatch) -> None:
    # Set API key
    monkeypatch.setenv("GARDEN_PLANT_ID_API_KEY", "test-key")

    # Mock Plant.id response
    respx.post(PLANT_ID_ENDPOINT).mock(
        return_value=httpx.Response(
            200,
            json={
                "suggestions": [
                    {
                        "name": "Rosa rubiginosa",
                        "probability": 0.74,
                        "plant_details": {
                            "scientific_name": "Rosa rubiginosa",
                            "common_names": ["Sweet briar"],
                            "wiki_description": {"value": "A species of rose."},
                            "taxonomy": {"genus": "Rosa"},
                            "synonyms": ["Rosa eglanteria"],
                            "url": "https://example/rosa-rubiginosa",
                        },
                        "similar_images": [],
                    }
                ]
            },
        )
    )

    out = identify_plant(image_url="https://ex/img.jpg")
    assert "candidates" in out and out["candidates"][0]["scientific_name"] == "Rosa rubiginosa"


@respx.mock
def test_identify_plant_with_base64(monkeypatch: pytest.MonkeyPatch) -> None:
    respx.post(PLANT_ID_ENDPOINT).mock(return_value=httpx.Response(200, json={"suggestions": []}))

    # Produce a tiny base64 just for shape
    img_b64 = base64.b64encode(b"fake").decode("ascii")
    # Provide per-request key (BYOK) to avoid env dependency
    out = identify_plant(
        image_base64=img_b64, content_type="image/jpeg", plant_id_api_key="user-key"
    )
    assert isinstance(out, dict) and "candidates" in out


def test_identify_plant_input_validation() -> None:
    with pytest.raises(ValueError):
        identify_plant()  # neither provided
    with pytest.raises(ValueError):
        identify_plant(image_url="x", image_base64="y")  # both provided


@respx.mock
def test_enrich_plants_queries_inat_and_wikipedia() -> None:
    # Mock iNaturalist
    respx.get(INAT_TAXA_ENDPOINT).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 420,
                        "rank": "species",
                        "preferred_common_name": "Sweet briar",
                        "iconic_taxon_name": "Plantae",
                        "wikipedia_url": "https://en.wikipedia.org/wiki/Rosa_rubiginosa",
                        "default_photo": {"medium_url": "https://ex/photo.jpg"},
                    }
                ]
            },
        )
    )

    # Mock Wikipedia
    respx.get(WIKI_SUMMARY_ENDPOINT + "Rosa_rubiginosa").mock(
        return_value=httpx.Response(
            200,
            json={
                "title": "Rosa rubiginosa",
                "extract": "A species of rose native to Europe and western Asia.",
                "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Rosa_rubiginosa"}},
                "originalimage": {"source": "https://upload.wikimedia.org/ex.jpg"},
            },
        )
    )

    out = enrich_plants(["Rosa rubiginosa"], max_results=2)
    assert out and out[0]["scientific_name"] == "Rosa rubiginosa"
    assert out[0]["wikipedia"]["title"] == "Rosa rubiginosa"
