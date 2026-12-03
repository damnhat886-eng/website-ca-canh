import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from backend import config


class HttpError(Exception):
    """Structured API error with HTTP status code."""

    def __init__(self, status_code: int, message: str, details: Optional[dict] = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.details = details


def hash_password(password: str) -> str:
    """Hash password with per-user random salt using PBKDF2-HMAC-SHA256."""
    if not password or len(password) < 6:
        raise HttpError(400, "Mật khẩu phải có ít nhất 6 ký tự.")
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256$120000${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_jwt(payload: dict, expires_in: int = config.JWT_EXPIRES_SECONDS) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    body = dict(payload)
    now = int(time.time())
    body["iat"] = now
    body["exp"] = now + expires_in

    h_enc = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_enc = _b64url_encode(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_enc}.{p_enc}".encode("ascii")
    sig = hmac.new(config.JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_enc}.{p_enc}.{_b64url_encode(sig)}"


def decode_jwt(token: str) -> dict:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise HttpError(401, "Token không hợp lệ.")
        h_enc, p_enc, s_enc = parts
        signing_input = f"{h_enc}.{p_enc}".encode("ascii")
        expected_sig = hmac.new(config.JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(s_enc)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise HttpError(401, "Chữ ký token không hợp lệ.")
        payload = json.loads(_b64url_decode(p_enc).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise HttpError(401, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")
        return payload
    except HttpError:
        raise
    except Exception:
        raise HttpError(401, "Không thể xác thực phiên đăng nhập.")


def extract_bearer_user(headers: dict) -> Optional[dict]:
    auth_header = headers.get("Authorization") or headers.get("authorization") or ""
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[7:].strip()
    if not token:
        return None
    return decode_jwt(token)


def require_auth(headers: dict) -> dict:
    user = extract_bearer_user(headers)
    if not user:
        raise HttpError(401, "Vui lòng đăng nhập để thực hiện thao tác này.")
    return user


def require_admin(headers: dict) -> dict:
    user = require_auth(headers)
    if user.get("role") != "ADMIN":
        raise HttpError(403, "Bạn không có quyền Quản trị viên để truy cập chức năng này.")
    return user
