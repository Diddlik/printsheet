import pytest

from app import fotos


@pytest.fixture(autouse=True)
def ohne_nach_upload_hooks(monkeypatch):
    """Keine echten Hooks (Freistellung, Gesicht) in Tests. Wer einen braucht, setzt ihn selbst."""
    monkeypatch.setattr(fotos, "nach_upload", [])
