import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import RealDictCursor

REPO_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = REPO_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)
else:
    load_dotenv(override=False)


def get_mode() -> str:
    """Return execution mode from .env (defaulting to REPLAY)."""
    return os.getenv("MODE", "REPLAY").strip().upper()


def get_db_config() -> dict[str, object]:
    """Read PostgreSQL connection settings from environment variables."""
    host = os.getenv("POSTGRES_HOST", "localhost").strip()
    port_raw = os.getenv("POSTGRES_PORT", "5432").strip()
    dbname = os.getenv("POSTGRES_DB", "").strip()
    user = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "").strip()

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError(f"POSTGRES_PORT must be an integer, got {port_raw!r}") from exc

    missing = [
        key
        for key, value in (
            ("POSTGRES_DB", dbname),
            ("POSTGRES_USER", user),
            ("POSTGRES_PASSWORD", password),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(
            f"Missing required variables in .env: {', '.join(missing)}"
        )

    return {
        "host": host,
        "port": port,
        "dbname": dbname,
        "user": user,
        "password": password,
    }


@contextmanager
def get_db_connection() -> Iterator[psycopg2.extensions.connection]:
    """Open a PostgreSQL connection in UTC and close it cleanly when done."""
    cfg = get_db_config()
    conn = psycopg2.connect(
        host=cfg["host"],
        port=cfg["port"],
        dbname=cfg["dbname"],
        user=cfg["user"],
        password=cfg["password"],
        cursor_factory=RealDictCursor,
        options="-c timezone=UTC",
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SET TIME ZONE 'UTC';")
        yield conn
    finally:
        conn.close()