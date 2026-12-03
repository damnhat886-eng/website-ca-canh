import re
from datetime import datetime, timezone
from typing import Any

from backend.db import get_db
from backend.middleware.auth import (
    HttpError,
    create_jwt,
    hash_password,
    require_admin,
    require_auth,
    verify_password,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "phone": user.get("phone") or "",
        "address": user.get("address") or "",
        "role": user["role"],
        "created_at": str(user.get("created_at") or ""),
    }


def register(body: dict[str, Any]) -> dict[str, Any]:
    full_name = (body.get("full_name") or "").strip()
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    phone = (body.get("phone") or "").strip()
    address = (body.get("address") or "").strip()

    if len(full_name) < 2:
        raise HttpError(400, "Họ tên phải có ít nhất 2 ký tự.")
    if not EMAIL_RE.match(email):
        raise HttpError(400, "Địa chỉ email không hợp lệ.")

    pw_hash = hash_password(password)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    with get_db() as db:
        existing = db.fetchone("SELECT id FROM users WHERE email = ?", (email,))
        if existing:
            raise HttpError(409, "Email này đã được đăng ký.")

        user_id = db.insert(
            """
            INSERT INTO users (full_name, email, password_hash, phone, address, role, created_at)
            VALUES (?, ?, ?, ?, ?, 'CUSTOMER', ?)
            """,
            (full_name, email, pw_hash, phone, address, now_iso),
        )
        user = db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))

    token = create_jwt({"id": user["id"], "email": user["email"], "role": user["role"], "full_name": user["full_name"]})
    return {"token": token, "user": _sanitize_user(user)}


def login(body: dict[str, Any]) -> dict[str, Any]:
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    if not email or not password:
        raise HttpError(400, "Vui lòng nhập đầy đủ email và mật khẩu.")

    with get_db() as db:
        user = db.fetchone("SELECT * FROM users WHERE email = ?", (email,))
        if not user or not verify_password(password, user["password_hash"]):
            raise HttpError(401, "Email hoặc mật khẩu không chính xác.")

    token = create_jwt({"id": user["id"], "email": user["email"], "role": user["role"], "full_name": user["full_name"]})
    return {"token": token, "user": _sanitize_user(user)}


def get_me(headers: dict) -> dict[str, Any]:
    claims = require_auth(headers)
    with get_db() as db:
        user = db.fetchone("SELECT * FROM users WHERE id = ?", (int(claims["id"]),))
        if not user:
            raise HttpError(404, "Không tìm thấy tài khoản.")
        return {"user": _sanitize_user(user)}


def update_profile(headers: dict, body: dict[str, Any]) -> dict[str, Any]:
    claims = require_auth(headers)
    full_name = (body.get("full_name") or "").strip()
    phone = (body.get("phone") or "").strip()
    address = (body.get("address") or "").strip()

    if len(full_name) < 2:
        raise HttpError(400, "Họ tên không hợp lệ.")

    with get_db() as db:
        db.execute(
            "UPDATE users SET full_name = ?, phone = ?, address = ? WHERE id = ?",
            (full_name, phone, address, int(claims["id"])),
        )
        user = db.fetchone("SELECT * FROM users WHERE id = ?", (int(claims["id"]),))
        return {"user": _sanitize_user(user), "message": "Cập nhật thông tin tài khoản thành công."}


def list_users_admin(headers: dict) -> dict[str, Any]:
    require_admin(headers)
    with get_db() as db:
        rows = db.fetchall(
            """
            SELECT u.id, u.full_name, u.email, u.phone, u.address, u.role, u.created_at,
                   COUNT(o.id) AS order_count,
                   COALESCE(SUM(CASE WHEN o.order_status <> 'CANCELLED' THEN o.total_amount ELSE 0 END), 0) AS total_spent
            FROM users u
            LEFT JOIN orders o ON o.user_id = u.id
            GROUP BY u.id
            ORDER BY u.id DESC
            """
        )
        return {"users": rows}
