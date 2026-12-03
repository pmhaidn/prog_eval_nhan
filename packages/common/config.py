"""Environment-driven configuration shared by the platforms.

Variables
---------
APP_ENV            production | development | test   (default: development)
DATA_DIR           directory for SQLite DB, secrets file, exports (default: ./data)
DATABASE_URL       SQLAlchemy URL; overrides DATA_DIR/<default db name>
APP_SECRET_KEY     JWT signing key. If unset, a random key is generated once and
                   stored in DATA_DIR/.secret_key (chmod 600).
SEED_DEMO_DATA     1 to insert demo users/tasks on start-up (never on by default)
CORS_ORIGINS       comma separated list of allowed origins (default: none)
LOCAL_TZ           IANA time-zone for "local hour" analytics (default Asia/Ho_Chi_Minh)
"""
from __future__ import annotations

import datetime as _dt
import os
import secrets
from pathlib import Path
from typing import List

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore


def app_env() -> str:
    return os.getenv("APP_ENV", "development").strip().lower()


def is_production() -> bool:
    return app_env() == "production"


def data_dir(project_root: str | os.PathLike | None = None) -> Path:
    base = os.getenv("DATA_DIR")
    path = Path(base) if base else Path(project_root or os.getcwd()) / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_url(default_db_name: str, project_root: str | os.PathLike | None = None) -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        return url
    return f"sqlite:///{(data_dir(project_root) / default_db_name).as_posix()}"


def secret_key(project_root: str | os.PathLike | None = None) -> str:
    key = os.getenv("APP_SECRET_KEY")
    if key:
        return key
    f = data_dir(project_root) / ".secret_key"
    if f.exists():
        return f.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    f.write_text(key, encoding="utf-8")
    try:
        os.chmod(f, 0o600)
    except OSError:
        pass
    return key


def seed_demo_enabled() -> bool:
    return os.getenv("SEED_DEMO_DATA", "0").strip() in {"1", "true", "yes"}


def cors_origins() -> List[str]:
    raw = os.getenv("CORS_ORIGINS", "").strip()
    return [o.strip() for o in raw.split(",") if o.strip()]


def local_tz():
    name = os.getenv("LOCAL_TZ", "Asia/Ho_Chi_Minh")
    if ZoneInfo is None:
        return _dt.timezone(_dt.timedelta(hours=7))
    try:
        return ZoneInfo(name)
    except Exception:
        return _dt.timezone(_dt.timedelta(hours=7))


def utcnow() -> _dt.datetime:
    """Naive UTC timestamp (matches existing SQLite columns)."""
    return _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)


def local_hour(ts: _dt.datetime | None = None) -> int:
    """Hour of day in LOCAL_TZ for a naive-UTC (or aware) timestamp."""
    ts = ts or utcnow()
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=_dt.timezone.utc)
    return ts.astimezone(local_tz()).hour
