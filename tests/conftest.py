from __future__ import annotations

from pathlib import Path

import pytest

import database.crypto as crypto
import database.database as db
import locales as lang


@pytest.fixture(autouse=True)
def reset_locale_state() -> None:
    """Avoid state leakage between tests due module-level globals."""
    lang._callbacks.clear()
    lang._strings = {}
    lang._current_lang = "en"
    yield
    lang._callbacks.clear()
    lang._strings = {}
    lang._current_lang = "en"


@pytest.fixture(autouse=True)
def temporary_vault(tmp_path, monkeypatch):
    """Select temporary vault paths before any test can initialise storage."""
    db_path = tmp_path / "data.db"
    salt_path = tmp_path / "salt.key"
    local_vault = Path(__file__).resolve().parents[1] / "database"
    monkeypatch.setattr(db, "DB_NAME", db_path)
    monkeypatch.setattr(crypto, "SALT_FILE", salt_path)
    monkeypatch.setattr(crypto, "_fernet", None)

    def guard_vault_paths() -> None:
        for path in (db.DB_NAME, crypto.SALT_FILE):
            resolved = Path(path).resolve()
            if resolved.is_relative_to(local_vault.resolve()) or not resolved.is_relative_to(tmp_path.resolve()):
                pytest.fail(f"Vault path must stay in the test directory: {resolved}")

    def guard_access(access):
        def checked_access(*args, **kwargs):
            guard_vault_paths()
            return access(*args, **kwargs)
        return checked_access

    guard_vault_paths()
    monkeypatch.setattr(db, "_connect", guard_access(db._connect))
    monkeypatch.setattr(crypto, "_load_or_create_salt", guard_access(crypto._load_or_create_salt))
    return {"db_path": db_path, "salt_path": salt_path}


@pytest.fixture
def isolated_storage(temporary_vault):
    db.init_db()
    return temporary_vault
