from contextlib import closing
import sqlite3

import pytest

import database.crypto as crypto
import database.database as db


MASTER_PASSWORD = "test-master-password"


@pytest.fixture
def legacy_vault(temporary_vault):
    crypto.init_crypto(MASTER_PASSWORD)
    with closing(sqlite3.connect(temporary_vault["db_path"])) as conn, conn:
        conn.execute("""
            CREATE TABLE data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                website TEXT NOT NULL,
                email TEXT NOT NULL,
                password TEXT NOT NULL
            )
        """)
        conn.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.executemany(
            "INSERT INTO data VALUES (?, ?, ?, ?)",
            [
                (4, "example.com", "alice@example.com", crypto.encrypt_password("test-secret-1")),
                (9, "example.org", "bob@example.org", crypto.encrypt_password("test-secret-2")),
            ],
        )
        conn.executemany(
            "INSERT INTO settings VALUES (?, ?)",
            [("language", "pt_br"), ("master_verifier", crypto.create_master_verifier())],
        )
    return temporary_vault


def _legacy_records(conn):
    return (
        conn.execute("SELECT id, website, email, password FROM data ORDER BY id").fetchall(),
        conn.execute("SELECT key, value FROM settings ORDER BY key").fetchall(),
    )


def test_legacy_migration_preserves_vault_on_first_and_second_run(legacy_vault) -> None:
    salt_path = legacy_vault["salt_path"]
    salt_before = salt_path.read_bytes()
    with closing(sqlite3.connect(legacy_vault["db_path"])) as conn:
        before = _legacy_records(conn)

        for _ in range(2):
            db.init_db()
            assert _legacy_records(conn) == before
            assert conn.execute("SELECT group_id FROM data").fetchall() == [(None,), (None,)]
            assert conn.execute("PRAGMA index_info(idx_data_group_id)").fetchone()[2] == "group_id"
            assert salt_path.read_bytes() == salt_before

    crypto.init_crypto("wrong-test-password")
    assert not crypto.verify_master_password(db.get_master_verifier())
    crypto.init_crypto(MASTER_PASSWORD)
    assert crypto.verify_master_password(db.get_master_verifier())
    assert db.get_setting("language") == "pt_br"
    assert db.fetch_grouped() == [(None, None, [
        (4, "example.com", "alice@example.com", "test-secret-1"),
        (9, "example.org", "bob@example.org", "test-secret-2"),
    ])]


def test_migration_failure_rolls_back_and_can_be_retried(legacy_vault) -> None:
    salt_before = legacy_vault["salt_path"].read_bytes()
    with closing(sqlite3.connect(legacy_vault["db_path"])) as conn:
        # This schema conflict makes the final migration statement fail.
        conn.execute("CREATE TABLE idx_data_group_id (id INTEGER)")
        before = _legacy_records(conn)
        schema_before = conn.execute("SELECT sql FROM sqlite_master ORDER BY name").fetchall()

        with pytest.raises(sqlite3.OperationalError, match="idx_data_group_id"):
            db.init_db()

        assert conn.execute("SELECT sql FROM sqlite_master ORDER BY name").fetchall() == schema_before
        assert _legacy_records(conn) == before
        assert legacy_vault["salt_path"].read_bytes() == salt_before

        conn.execute("DROP TABLE idx_data_group_id")
        db.init_db()
        assert _legacy_records(conn) == before
        assert crypto.verify_master_password(db.get_master_verifier())


def test_group_lifecycle_preserves_credentials_and_enforces_reference(isolated_storage) -> None:
    crypto.init_crypto(MASTER_PASSWORD)
    zebra = db.create_group(" Zebra ")
    study = db.create_group("Álgebra")
    db.save_to_db("example.com", "alice@example.com", "test-password-a")
    db.save_in_group(("example.org", "bob@example.org", "test-password-b"), zebra)
    rows = db.fetch_all()
    first, second = rows[0][0], rows[1][0]

    assert db.list_groups() == [(study, "Álgebra"), (zebra, "Zebra")]
    assert db.fetch_grouped() == [(None, None, rows[:1]), (study, "Álgebra", []), (zebra, "Zebra", rows[1:])]

    with closing(sqlite3.connect(isolated_storage["db_path"])) as conn:
        raw_records = _legacy_records(conn)
        db.move_to_group(first, study)
        db.move_to_group(second, None)
        with pytest.raises(sqlite3.IntegrityError):
            db.move_to_group(first, -1)
        with pytest.raises(sqlite3.IntegrityError):
            db.save_in_group(("example.net", "fake@example.net", "unused"), -1)
        assert _legacy_records(conn) == raw_records

        db.rename_group(study, " Arquivo ")
        db.init_db()
        assert db.fetch_grouped() == [(None, None, rows[1:]), (study, "Arquivo", rows[:1]), (zebra, "Zebra", [])]
        db.delete_group(study)
        assert db.fetch_grouped() == [(None, None, rows), (zebra, "Zebra", [])]
        assert _legacy_records(conn) == raw_records


def test_group_name_validation_is_unicode_case_insensitive(isolated_storage) -> None:
    finance = db.create_group(" Finanças ")
    other = db.create_group("Other")

    with pytest.raises(db.EmptyGroupNameError):
        db.create_group(" \t ")
    with pytest.raises(db.EmptyGroupNameError):
        db.rename_group(finance, "")
    with pytest.raises(db.DuplicateGroupNameError):
        db.create_group(" FINANÇAS ")
    with pytest.raises(db.DuplicateGroupNameError):
        db.rename_group(other, "finanças")

    db.rename_group(finance, "FINANÇAS")
    assert db.list_groups() == [(finance, "FINANÇAS"), (other, "Other")]
