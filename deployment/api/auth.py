"""Local account and signed-cookie session utilities (no public registration)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

ALLOWED_ROLES = {"admin", "teacher"}
PBKDF2_ITERATIONS = 260_000


class AuthConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Account:
    username: str
    role: str
    password_hash: str


@dataclass(frozen=True)
class User:
    username: str
    role: str

    @property
    def role_label(self) -> str:
        return {"admin": "管理员", "teacher": "老师"}.get(self.role, self.role)


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("password must contain at least 8 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    return f"pbkdf2_sha256${int(iterations)}${_b64e(salt)}${_b64e(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, iter_s, salt_s, digest_s = str(encoded).split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        salt = _b64d(salt_s)
        expected = _b64d(digest_s)
        if iterations < 10_000 or iterations > 5_000_000:
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, iterations)
        return hmac.compare_digest(candidate, expected)
    except Exception:  # noqa: BLE001
        return False


# A valid-format dummy hash equalizes timing when a username does not exist.
DUMMY_PASSWORD_HASH = hash_password("not-a-real-password", iterations=PBKDF2_ITERATIONS)


def load_accounts(path: str | os.PathLike) -> dict[str, Account]:
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except OSError:
        raise AuthConfigError(
            f"accounts file not found: {p}. Run scripts/setup_cpu.sh from the repository root first."
        ) from None
    except json.JSONDecodeError as exc:
        raise AuthConfigError(f"invalid accounts JSON: {exc}") from None
    entries = data.get("accounts") if isinstance(data, dict) else data
    if not isinstance(entries, list) or not entries:
        raise AuthConfigError("accounts file must contain a non-empty 'accounts' list")
    accounts: dict[str, Account] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise AuthConfigError("each account must be an object")
        username = str(entry.get("username") or "").strip()
        role = str(entry.get("role") or "").strip()
        password_hash = str(entry.get("password_hash") or "")
        if not username or role not in ALLOWED_ROLES:
            raise AuthConfigError(
                "only the 'admin' and 'teacher' roles are supported; each account needs username/role/password_hash"
            )
        if not password_hash.startswith("pbkdf2_sha256$"):
            raise AuthConfigError(f"account {username!r} has an unsupported password hash")
        if username in accounts:
            raise AuthConfigError(f"duplicate username in accounts file: {username!r}")
        accounts[username] = Account(username=username, role=role, password_hash=password_hash)
    return accounts


def load_session_secret(path: str | os.PathLike) -> bytes:
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError:
        raise AuthConfigError(
            f"session secret file not found: {p}. Run scripts/setup_cpu.sh from the repository root first."
        ) from None
    raw = raw.strip()
    if len(raw) < 32:
        raise AuthConfigError("session secret must contain at least 32 bytes")
    return raw


class SessionManager:
    """HMAC-SHA256 signed stateless session cookie value."""

    def __init__(self, secret: bytes, ttl_seconds: int):
        if len(secret) < 16:
            raise AuthConfigError("session signing secret is too short")
        self._secret = bytes(secret)
        self.ttl_seconds = int(ttl_seconds)

    def create(self, user: User) -> str:
        now = int(time.time())
        payload = {
            "sub": user.username,
            "role": user.role,
            "iat": now,
            "exp": now + self.ttl_seconds,
        }
        body = _b64e(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        sig = hmac.new(self._secret, body.encode("ascii"), hashlib.sha256).digest()
        return body + "." + _b64e(sig)

    def verify(self, token: str | None) -> dict | None:
        if not token or not isinstance(token, str) or token.count(".") != 1:
            return None
        body, sig_s = token.split(".", 1)
        expected = hmac.new(self._secret, body.encode("ascii", errors="ignore"), hashlib.sha256).digest()
        try:
            supplied = _b64d(sig_s)
        except Exception:  # noqa: BLE001
            return None
        if not hmac.compare_digest(supplied, expected):
            return None
        try:
            payload = json.loads(_b64d(body).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(payload, dict):
            return None
        if int(payload.get("exp") or 0) <= int(time.time()):
            return None
        if str(payload.get("role") or "") not in ALLOWED_ROLES:
            return None
        return payload
