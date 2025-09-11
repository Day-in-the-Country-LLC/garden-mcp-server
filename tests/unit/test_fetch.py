from __future__ import annotations

import httpx
import respx

from garden_mcp_server.tools.fetch import fetch_url_text


@respx.mock
def test_fetch_url_text_extracts_from_html() -> None:
    html_doc = """
    <html lang="en">
      <head>
        <title>Tomato Growing Guide</title>
        <meta name="description" content="Learn how to grow tomatoes" />
      </head>
      <body>
        <header>Header</header>
        <main>
          <p>Tomatoes need full sun and well-drained soil to thrive.</p>
          <p>Space plants adequately and stake indeterminate varieties.</p>
        </main>
        <footer>Footer</footer>
      </body>
    </html>
    """
    respx.get("https://ex/guide").mock(
        return_value=httpx.Response(200, text=html_doc, headers={"content-type": "text/html"})
    )
    out = fetch_url_text("https://ex/guide", max_chars=500)
    assert out["title"] == "Tomato Growing Guide"
    assert "full sun" in out["text"]
    assert out["language"] == "en"


@respx.mock
def test_fetch_url_text_plain_text() -> None:
    respx.get("https://ex/plain").mock(
        return_value=httpx.Response(
            200, text="A plain text resource about compost.", headers={"content-type": "text/plain"}
        )
    )
    out = fetch_url_text("https://ex/plain")
    assert out["text"].startswith("A plain text resource")
    assert out["title"] is None


@respx.mock
def test_fetch_url_text_batch() -> None:
    # Two successful pages and one error
    respx.get("https://ex/a").mock(
        return_value=httpx.Response(
            200,
            text="<html><body><p>Page with enough content for extraction.</p></body></html>",
            headers={"content-type": "text/html"},
        )
    )
    respx.get("https://ex/b").mock(
        return_value=httpx.Response(
            200, text="Plain text content.", headers={"content-type": "text/plain"}
        )
    )
    respx.get("https://ex/err").mock(return_value=httpx.Response(404, text="Not found"))

    from garden_mcp_server.tools.fetch import fetch_url_text_batch

    out = fetch_url_text_batch(["https://ex/a", "https://ex/b", "https://ex/err"])
    assert len(out) == 3
    assert out[0]["url"].endswith("/a")
    assert "text" in out[1]
    assert out[2]["url"].endswith("/err") and "error" in out[2]
