import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import groupby
from unicodedata import combining, normalize

from database.crypto import encrypt_password, decrypt_password
from utils.paths import get_app_data_dir

DB_NAME = get_app_data_dir() / "data.db"
MASTER_VERIFIER_KEY = "master_verifier"

Credential = tuple[int, str, str, str | None]


class EmptyGroupNameError(ValueError):
    pass


class DuplicateGroupNameError(ValueError):
    pass


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_NAME)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Creates or upgrades the vault schema in one transaction."""
    with _connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                website TEXT NOT NULL,
                email TEXT NOT NULL,
                password TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS credential_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                name_key TEXT NOT NULL UNIQUE
            )
        """)
        columns = {column[1] for column in conn.execute("PRAGMA table_info(data)")}
        if "group_id" not in columns:
            conn.execute("""
                ALTER TABLE data ADD COLUMN group_id INTEGER
                REFERENCES credential_groups(id) ON DELETE SET NULL
            """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_data_group_id ON data(group_id)")


def get_setting(key: str, default: str = "") -> str:
    """Returns the value for a settings key, or *default* if not found."""
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
    return row[0] if row else default


def set_setting(key: str, value: str) -> None:
    """Inserts or updates a settings key-value pair."""
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def get_master_verifier() -> str:
    """Returns the encrypted master-password verifier token, if present."""
    return get_setting(MASTER_VERIFIER_KEY, "")


def set_master_verifier(verifier_token: str) -> None:
    """Persists the encrypted master-password verifier token."""
    set_setting(MASTER_VERIFIER_KEY, verifier_token)


def has_saved_passwords() -> bool:
    """Returns True when there is at least one credential row."""
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM data LIMIT 1")
        return cursor.fetchone() is not None


def has_any_decryptable_password() -> bool:
    """
    Returns True when at least one encrypted password can be decrypted with the
    currently initialised key.
    """
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM data")
        rows = cursor.fetchall()
    for (encrypted_password,) in rows:
        try:
            decrypt_password(encrypted_password)
            return True
        except ValueError:
            continue
    return False


def save_to_db(website: str, email: str, password: str) -> None:
    """Saves data to the SQLite database with the password encrypted."""
    save_in_group((website, email, password), None)


def save_in_group(credential: tuple[str, str, str], group_id: int | None) -> None:
    website, email, password = credential
    encrypted = encrypt_password(password)
    with _connect() as conn:
        conn.execute(
            "INSERT INTO data (website, email, password, group_id) VALUES (?, ?, ?, ?)",
            (website, email, encrypted, group_id),
        )


def update_in_db(row_id: int, website: str, email: str, password: str) -> None:
    """Updates an existing record with the password encrypted."""
    encrypted = encrypt_password(password)
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE data SET website = ?, email = ?, password = ? WHERE id = ?",
            (website, email, encrypted, row_id),
        )


def fetch_all() -> list[Credential]:
    """Returns all records from the database with passwords decrypted."""
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, website, email, password FROM data")
        rows = cursor.fetchall()
    return [_decrypt_credential(row) for row in rows]


def _decrypt_credential(row: tuple[int, str, str, str]) -> Credential:
    row_id, website, email, encrypted_password = row
    try:
        decrypted = decrypt_password(encrypted_password)
    except ValueError:
        decrypted = None
    return row_id, website, email, decrypted


def fetch_grouped() -> list[tuple[int | None, str | None, list[Credential]]]:
    """Returns all sections, including empty groups and the ungrouped section."""
    with _connect() as conn:
        rows = conn.execute("""
            WITH sections AS (
                SELECT NULL AS id, NULL AS name
                UNION ALL
                SELECT id, name FROM credential_groups
            )
            SELECT sections.id, sections.name, data.id, data.website, data.email, data.password
            FROM sections
            LEFT JOIN data ON data.group_id IS sections.id
            ORDER BY sections.id, data.id
        """).fetchall()
    sections = [
        (group_id, name, [_decrypt_credential(row[2:]) for row in section if row[2] is not None])
        for (group_id, name), section in groupby(rows, key=lambda row: row[:2])
    ]
    return sorted(sections, key=lambda section: _name_sort_key(section[1] or ""))

def delete_from_db(row_id: int) -> None:
    """Deletes a record from the database."""
    with _connect() as conn:
        conn.execute("DELETE FROM data WHERE id = ?", (row_id,))


def list_groups() -> list[tuple[int, str]]:
    with _connect() as conn:
        groups = conn.execute("SELECT id, name FROM credential_groups").fetchall()
    return sorted(groups, key=lambda group: _name_sort_key(group[1]))


def _name_sort_key(name: str) -> tuple[str, str]:
    folded = name.casefold()
    base = "".join(char for char in normalize("NFD", folded) if not combining(char))
    return base, folded


def _group_name(name: str) -> tuple[str, str]:
    name = name.strip()
    if not name:
        raise EmptyGroupNameError()
    return name, name.casefold()


def create_group(name: str) -> int:
    name, name_key = _group_name(name)
    with _connect() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO credential_groups (name, name_key) VALUES (?, ?)",
                (name, name_key),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateGroupNameError() from exc
        return cursor.lastrowid


def rename_group(group_id: int, name: str) -> None:
    name, name_key = _group_name(name)
    with _connect() as conn:
        try:
            conn.execute(
                "UPDATE credential_groups SET name = ?, name_key = ? WHERE id = ?",
                (name, name_key, group_id),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateGroupNameError() from exc


def delete_group(group_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM credential_groups WHERE id = ?", (group_id,))


def move_to_group(row_id: int, group_id: int | None) -> None:
    with _connect() as conn:
        conn.execute("UPDATE data SET group_id = ? WHERE id = ?", (group_id, row_id))
