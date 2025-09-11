"""URL fetching and content extraction utilities.

Provides a tool-friendly function to fetch a URL and extract readable text
without using an LLM. Intended for client-side RAG flows where the LLM remains
on the client.
"""

from __future__ import annotations

import re
from typing import Any

import httpx
from lxml import html


def _clean_whitespace(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _extract_html_text(document: html.HtmlElement) -> str:
    # Remove noisy elements.
    for xp in (
        "//script",
        "//style",
        "//noscript",
        "//nav",
        "//footer",
        "//header",
        "//form",
        "//aside",
    ):
        for node in document.xpath(xp):
            node.getparent().remove(node)

    # Prefer article/main content if present, else use body.
    candidates = document.xpath("//article") or document.xpath("//main")
    nodes = candidates or [document.xpath("//body")[0] if document.xpath("//body") else document]

    # Gather paragraphs.
    texts: list[str] = []
    for n in nodes:
        for p in n.xpath(".//p"):
            t = p.text_content().strip()
            if len(t) >= 40:  # skip very short fragments
                texts.append(_clean_whitespace(t))

    # Fallback to overall text if paragraphs were too sparse.
    if not texts:
        texts = [_clean_whitespace(nodes[0].text_content())]
    return "\n\n".join(t for t in texts if t)


def fetch_url_text(url: str, max_chars: int = 20000, include_html: bool = False) -> dict[str, Any]:
    """Fetch a URL and return extracted text and metadata (no LLM involved).

    Args:
        url: Absolute URL to fetch (HTTP/HTTPS).
        max_chars: Trim extracted text to this length for efficiency.
        include_html: Include raw HTML in output for debugging (off by default).

    Returns:
        Dict with keys: `url`, `title`, `description`, `language`, `text`, and
        optionally `html` when include_html=True.
    """

    headers = {"User-Agent": "garden-mcp/1.0 (+fetch)"}
    with httpx.Client(follow_redirects=True, timeout=20.0, headers=headers) as client:
        resp = client.get(url)
        resp.raise_for_status()

        ctype = resp.headers.get("content-type", "").lower()
        result: dict[str, Any] = {"url": str(resp.url)}

        if "text/html" in ctype or "application/xhtml" in ctype:
            doc = html.fromstring(resp.text)
            title_el = doc.xpath("//title")
            meta_desc = doc.xpath(
                "//meta[translate(@name,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='description']/@content"
            )
            meta_lang = doc.xpath(
                "//html/@lang | //meta[@http-equiv='content-language']/@content"
            )

            result["title"] = title_el[0].text.strip() if title_el else None
            result["description"] = meta_desc[0].strip() if meta_desc else None
            result["language"] = (meta_lang[0].split(",")[0] if meta_lang else None)

            text = _extract_html_text(doc)
            result["text"] = text[: max(0, int(max_chars))]
            if include_html:
                result["html"] = resp.text
            return result

        # For plain text or other content types, return response text directly.
        raw = resp.text
        result["title"] = None
        result["description"] = None
        result["language"] = None
        result["text"] = raw[: max(0, int(max_chars))]
        if include_html:
            result["html"] = raw
        return result


def fetch_url_text_batch(
    urls: list[str], max_chars: int = 20000, include_html: bool = False
) -> list[dict[str, Any]]:
    """Fetch multiple URLs and extract text for each (sequential; no LLM).

    Args:
        urls: List of HTTP/HTTPS URLs.
        max_chars: Trim extracted text to this length per page.
        include_html: Include raw HTML per page (off by default).

    Returns:
        A list of per-URL results (same schema as `fetch_url_text`). Errors are
        reported per item as `{"url": ..., "error": "..."}`.
    """

    out: list[dict[str, Any]] = []
    for u in urls:
        try:
            out.append(fetch_url_text(u, max_chars=max_chars, include_html=include_html))
        except Exception as exc:  # pragma: no cover - exercised in tests
            out.append({"url": u, "error": str(exc)})
    return out
