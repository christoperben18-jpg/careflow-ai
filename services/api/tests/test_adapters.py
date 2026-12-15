from uuid import uuid4

import pytest
from app.models import Config, settings
from app.provider import provider
from app.storage import LocalStorage


def test_private_storage(tmp_path):
    store = LocalStorage(tmp_path)
    tenant = uuid4()
    key = store.put(tenant, b"synthetic", "text/plain")
    assert store.read(tenant, key) == b"synthetic"
    with pytest.raises(FileNotFoundError):
        store.read(uuid4(), key)
    with pytest.raises(ValueError):
        store.read(tenant, "../secret")


@pytest.mark.parametrize(
    "data,media",
    [
        (b"", "text/plain"),
        (b"x", "application/pdf"),
        (b"\xff", "text/plain"),
        (b"x", "text/html"),
        (b"x" * 10485761, "text/plain"),
    ],
)
def test_validation(tmp_path, data, media):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path).put(uuid4(), data, media)


def test_provider(monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    assert provider().probe() == "careflow-offline"
    monkeypatch.setenv("AI_PROVIDER", "invalid")
    with pytest.raises(ValueError):
        provider()
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(KeyError):
        provider()


def test_embedding_dimension_guard(monkeypatch):
    monkeypatch.setenv("OPENAI_EMBEDDING_DIMENSIONS", "384")
    with pytest.raises(ValueError):
        settings()
    monkeypatch.setenv("OPENAI_EMBEDDING_DIMENSIONS", "256")
    assert settings().profile == Config().profile
