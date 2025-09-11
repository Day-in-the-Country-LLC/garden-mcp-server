from __future__ import annotations

from garden_mcp_server.storage import SignedUrlPair, generate_gcs_signed_upload_url


class _FakeBlob:
    def __init__(self, bucket, name):
        self.bucket = bucket
        self.name = name

    def generate_signed_url(
        self, version: str, expiration, method: str, content_type: str | None = None
    ):
        assert version == "v4"
        assert method in {"PUT", "GET"}
        if method == "PUT":
            assert content_type is not None
            return f"https://signed.put/{self.name}"
        return f"https://signed.get/{self.name}"


class _FakeBucket:
    def __init__(self, name):
        self.name = name

    def blob(self, name):
        return _FakeBlob(self, name)


class _FakeClient:
    def __init__(self):
        pass

    def bucket(self, name):
        return _FakeBucket(name)


def test_generate_gcs_signed_upload_url(monkeypatch) -> None:
    # Monkeypatch google.cloud.storage.Client
    class _M:
        class storage:  # type: ignore
            Client = _FakeClient

    monkeypatch.setitem(__import__("sys").modules, "google.cloud.storage", _M.storage)

    pair = generate_gcs_signed_upload_url(
        file_name="uploads/test.jpg",
        content_type="image/jpeg",
        expires_seconds=600,
        bucket="test-bucket",
    )
    assert isinstance(pair, SignedUrlPair)
    assert pair.upload_url.startswith("https://signed.put/")
    assert pair.get_url.startswith("https://signed.get/")
