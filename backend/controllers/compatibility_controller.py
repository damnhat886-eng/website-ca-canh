from typing import Any

from backend.controllers.catalog_controller import _validate_bio
from backend.db import get_db
from backend.middleware.auth import HttpError, require_admin
from backend.services.chatbot_service import generate_chat_reply
from backend.services.compatibility_engine import check_compatibility

VALID_RULE_STATUSES = ("COMPATIBLE", "WARNING", "INCOMPATIBLE")


def chat(body: dict[str, Any]) -> dict[str, Any]:
    message = body.get("message") or ""
    with get_db() as db:
        return generate_chat_reply(db, message)


def check(body: dict[str, Any]) -> dict[str, Any]:
    raw_ids = body.get("product_ids") or []
    if not isinstance(raw_ids, list):
        raise HttpError(400, "Danh sách product_ids không hợp lệ.")
    try:
        product_ids = [int(x) for x in raw_ids]
    except (TypeError, ValueError):
        raise HttpError(400, "Mã sản phẩm không hợp lệ.")

    tank_ph = None
    tank_temp = None
    if body.get("tank_ph") not in (None, ""):
        try:
            tank_ph = float(body["tank_ph"])
        except (TypeError, ValueError):
            raise HttpError(400, "Thông số pH bể không hợp lệ.")
    if body.get("tank_temp") not in (None, ""):
        try:
            tank_temp = float(body["tank_temp"])
        except (TypeError, ValueError):
            raise HttpError(400, "Thông số nhiệt độ bể không hợp lệ.")

    with get_db() as db:
        return check_compatibility(db, product_ids, tank_ph=tank_ph, tank_temp=tank_temp)


def list_rules(query: dict[str, list[str]]) -> dict[str, Any]:
    species_id = query.get("species_id", [""])[0].strip()
    status_filter = query.get("status", [""])[0].strip().upper()

    where = ["1=1"]
    params: list[Any] = []
    if species_id.isdigit():
        sid = int(species_id)
        where.append("(cr.species_a_id = ? OR cr.species_b_id = ?)")
        params.extend([sid, sid])
    if status_filter in VALID_RULE_STATUSES:
        where.append("cr.status = ?")
        params.append(status_filter)

    sql = f"""
        SELECT cr.id, cr.species_a_id, cr.species_b_id, cr.status, cr.reason,
               pa.name AS species_a_name, pa.image_url AS species_a_image,
               pb.name AS species_b_name, pb.image_url AS species_b_image
        FROM compatibility_rules cr
        JOIN products pa ON pa.id = cr.species_a_id
        JOIN products pb ON pb.id = cr.species_b_id
        WHERE {' AND '.join(where)}
        ORDER BY cr.id DESC
    """
    with get_db() as db:
        rules = db.fetchall(sql, params)
        return {"rules": rules, "total": len(rules)}


def upsert_rule(headers: dict, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    try:
        a = int(body["species_a_id"])
        b = int(body["species_b_id"])
    except (KeyError, TypeError, ValueError):
        raise HttpError(400, "Vui lòng chọn 2 loài cá hợp lệ.")
    if a == b:
        raise HttpError(400, "Hai loài cá trong quy tắc phải khác nhau.")

    status = (body.get("status") or "").upper()
    if status not in VALID_RULE_STATUSES:
        raise HttpError(400, "Trạng thái phải là COMPATIBLE, WARNING hoặc INCOMPATIBLE.")
    reason = (body.get("reason") or "").strip()
    if len(reason) < 3:
        raise HttpError(400, "Vui lòng nhập lý do sinh học cho quy tắc này.")

    low, high = min(a, b), max(a, b)
    with get_db() as db:
        existing = db.fetchone(
            """
            SELECT id FROM compatibility_rules
            WHERE (species_a_id = ? AND species_b_id = ?) OR (species_a_id = ? AND species_b_id = ?)
            """,
            (low, high, high, low),
        )
        if existing:
            db.execute(
                "UPDATE compatibility_rules SET status = ?, reason = ? WHERE id = ?",
                (status, reason, existing["id"]),
            )
            rule_id = int(existing["id"])
        else:
            rule_id = db.insert(
                "INSERT INTO compatibility_rules (species_a_id, species_b_id, status, reason) VALUES (?, ?, ?, ?)",
                (low, high, status, reason),
            )
        rule = db.fetchone(
            """
            SELECT cr.*, pa.name AS species_a_name, pb.name AS species_b_name
            FROM compatibility_rules cr
            JOIN products pa ON pa.id = cr.species_a_id
            JOIN products pb ON pb.id = cr.species_b_id
            WHERE cr.id = ?
            """,
            (rule_id,),
        )
        return {"rule": rule, "message": "Đã lưu quy tắc tương thích."}


def delete_rule(headers: dict, rule_id: int) -> dict[str, Any]:
    require_admin(headers)
    with get_db() as db:
        db.execute("DELETE FROM compatibility_rules WHERE id = ?", (rule_id,))
        return {"message": "Đã xóa quy tắc tương thích."}


def update_biological_profile(headers: dict, product_id: int, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    bio = _validate_bio(body)
    with get_db() as db:
        prod = db.fetchone("SELECT id FROM products WHERE id = ?", (product_id,))
        if not prod:
            raise HttpError(404, "Không tìm thấy sản phẩm cá.")
        existing = db.fetchone("SELECT product_id FROM fish_biological_profiles WHERE product_id = ?", (product_id,))
        if existing:
            db.execute(
                """
                UPDATE fish_biological_profiles
                SET scientific_name = ?, min_ph = ?, max_ph = ?, min_temp = ?, max_temp = ?, temperament = ?, max_size_cm = ?
                WHERE product_id = ?
                """,
                (
                    bio["scientific_name"],
                    bio["min_ph"],
                    bio["max_ph"],
                    bio["min_temp"],
                    bio["max_temp"],
                    bio["temperament"],
                    bio["max_size_cm"],
                    product_id,
                ),
            )
        else:
            db.execute(
                """
                INSERT INTO fish_biological_profiles
                    (product_id, scientific_name, min_ph, max_ph, min_temp, max_temp, temperament, max_size_cm)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    bio["scientific_name"],
                    bio["min_ph"],
                    bio["max_ph"],
                    bio["min_temp"],
                    bio["max_temp"],
                    bio["temperament"],
                    bio["max_size_cm"],
                ),
            )
        profile = db.fetchone("SELECT * FROM fish_biological_profiles WHERE product_id = ?", (product_id,))
        return {"biological_profile": profile, "message": "Đã cập nhật thông số sinh học."}
