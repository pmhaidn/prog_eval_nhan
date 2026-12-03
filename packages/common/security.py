"""Password hashing, JWT tokens and FastAPI auth dependencies.

* Passwords: scrypt (stdlib) with per-user random salt. Legacy unsalted/fixed-salt
  SHA-256 hashes are still verified so existing accounts can log in once; callers
  should re-hash with :func:`hash_password` when :func:`needs_rehash` is True.
* Tokens: PyJWT HS256 signed with config.secret_key(); 'sub', 'role', 'exp'.
* FastAPI: :func:`make_auth` builds ``current_user`` / ``optional_user`` /
  ``require_roles`` dependencies from a project-specific user loader.
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import hmac
import os
import secrets
from typing import Any, Callable, Dict, Iterable, Optional

import jwt
from fastapi import HTTPException, Request

from . import config

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2 ** 14, 8, 1
TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", "12"))
COOKIE_NAME = "access_token"

ROLE_STUDENT = "student"
ROLE_INSTRUCTOR = "instructor"
ROLE_ADMIN = "admin"
STAFF_ROLES = (ROLE_INSTRUCTOR, ROLE_ADMIN)


def _normalize_role(role: Optional[str]) -> str:
    r = (role or "").strip().lower()
    if r in {"teacher", "lecturer", "giang_vien", "instructor"}:
        return ROLE_INSTRUCTOR
    if r in {"admin", "administrator", "researcher"}:
        return ROLE_ADMIN
    return ROLE_STUDENT


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return "scrypt$%d$%d$%d$%s$%s" % (_SCRYPT_N, _SCRYPT_R, _SCRYPT_P,
                                      base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def verify_password(password: str, stored: Optional[str], legacy_salts: Iterable[str] = ("",)) -> bool:
    if not stored or password is None:
        return False
    if stored.startswith("scrypt$"):
        try:
            _, n, r, p, salt_b64, dk_b64 = stored.split("$")
            dk = hashlib.scrypt(password.encode("utf-8"), salt=base64.b64decode(salt_b64),
                                n=int(n), r=int(r), p=int(p), dklen=len(base64.b64decode(dk_b64)))
            return hmac.compare_digest(dk, base64.b64decode(dk_b64))
        except (ValueError, TypeError):
            return False
    # Legacy SHA-256 hex digests (optionally with a fixed salt prefix/suffix).
    for salt in legacy_salts:
        for candidate in (salt + password, password + salt):
            if hmac.compare_digest(hashlib.sha256(candidate.encode("utf-8")).hexdigest(), stored):
                return True
    return False


def needs_rehash(stored: Optional[str]) -> bool:
    return not (stored or "").startswith("scrypt$")


def validate_new_password(password: str) -> Optional[str]:
    if len(password or "") < 8:
        return "Mật khẩu phải có ít nhất 8 ký tự."
    if password.lower() in {"student123", "instructor123", "admin@123", "student@123", "12345678", "password"}:
        return "Mật khẩu quá phổ biến, vui lòng chọn mật khẩu khác."
    return None


# ------------------------------------------------------------------- tokens
def create_token(user_id: str, role: str, extra: Optional[Dict[str, Any]] = None,
                 ttl_hours: int = TOKEN_TTL_HOURS, project_root: Any = None) -> str:
    now = _dt.datetime.now(_dt.timezone.utc)
    payload = {"sub": str(user_id), "role": _normalize_role(role), "iat": now,
               "exp": now + _dt.timedelta(hours=ttl_hours)}
    if extra:
        payload.update(extra)
    return jwt.encode(payload, config.secret_key(project_root), algorithm="HS256")


def decode_token(token: str, project_root: Any = None) -> Optional[Dict[str, Any]]:
    try:
        return jwt.decode(token, config.secret_key(project_root), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def set_auth_cookie(response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax",
                        secure=config.is_production(), max_age=TOKEN_TTL_HOURS * 3600, path="/")


def clear_auth_cookie(response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


class LoginRateLimiter:
    """In-memory limiter: max ``attempts`` failures per key within ``window_s``."""

    def __init__(self, attempts: int = 8, window_s: int = 600):
        self.attempts, self.window_s = attempts, window_s
        self._fails: Dict[str, list] = {}

    def _prune(self, key: str) -> list:
        now = _dt.datetime.now().timestamp()
        items = [t for t in self._fails.get(key, []) if now - t < self.window_s]
        self._fails[key] = items
        return items

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.attempts

    def fail(self, key: str) -> None:
        self._prune(key).append(_dt.datetime.now().timestamp())

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)


# --------------------------------------------------------- FastAPI helpers
class Principal(dict):
    """Authenticated user: {'id', 'role', 'name', ...}."""

    @property
    def id(self) -> str:
        return self["id"]

    @property
    def role(self) -> str:
        return self["role"]

    @property
    def is_staff(self) -> bool:
        return self["role"] in STAFF_ROLES


def make_auth(load_user: Callable[[str], Optional[Dict[str, Any]]], project_root: Any = None):
    """Return (optional_user, current_user, require_roles) FastAPI dependencies.

    ``load_user(user_id)`` must return a dict with at least 'id' and 'role'
    (and optionally 'name', 'is_active') or None.
    """

    def _extract(request: Request) -> Optional[str]:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return request.cookies.get(COOKIE_NAME)

    def optional_user(request: Request) -> Optional[Principal]:
        token = _extract(request)
        if not token:
            return None
        claims = decode_token(token, project_root)
        if not claims:
            return None
        user = load_user(claims.get("sub", ""))
        if not user or user.get("is_active") is False:
            return None
        return Principal({**user, "role": _normalize_role(user.get("role"))})

    def current_user(request: Request) -> Principal:
        user = optional_user(request)
        if user is None:
            raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")
        return user

    def require_roles(*roles: str):
        wanted = {_normalize_role(r) for r in roles}

        def _dep(request: Request) -> Principal:
            user = current_user(request)
            if user.role not in wanted:
                raise HTTPException(status_code=403, detail="Bạn không có quyền thực hiện thao tác này.")
            return user
        return _dep

    return optional_user, current_user, require_roles


def ensure_self_or_staff(user: Principal, student_id: str) -> None:
    if user.is_staff:
        return
    if str(user.id) != str(student_id):
        raise HTTPException(status_code=403, detail="Bạn chỉ được xem dữ liệu của chính mình.")
