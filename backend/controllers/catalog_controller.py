from typing import Any

from backend.db import get_db
from backend.middleware.auth import HttpError, require_admin, require_auth
from backend.services.compatibility_engine import check_compatibility

VALID_CAT_TYPES = ("FISH", "ACCESSORY")
VALID_TEMPERAMENTS = ("PEACEFUL", "SEMI_AGGRESSIVE", "AGGRESSIVE")


def list_categories() -> dict[str, Any]:
    with get_db() as db:
        rows = db.fetchall(
            """
            SELECT c.id, c.name, c.type, COUNT(p.id) AS product_count
            FROM categories c
            LEFT JOIN products p ON p.category_id = c.id
            GROUP BY c.id
            ORDER BY c.type DESC, c.id ASC
            """
        )
        return {"categories": rows}


def create_category(headers: dict, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    name = (body.get("name") or "").strip()
    cat_type = (body.get("type") or "").upper()
    if len(name) < 2:
        raise HttpError(400, "Tên danh mục phải có ít nhất 2 ký tự.")
    if cat_type not in VALID_CAT_TYPES:
        raise HttpError(400, "Loại danh mục phải là FISH hoặc ACCESSORY.")

    with get_db() as db:
        existing = db.fetchone("SELECT id FROM categories WHERE name = ?", (name,))
        if existing:
            raise HttpError(409, "Danh mục này đã tồn tại.")
        cat_id = db.insert("INSERT INTO categories (name, type) VALUES (?, ?)", (name, cat_type))
        cat = db.fetchone("SELECT * FROM categories WHERE id = ?", (cat_id,))
        return {"category": cat}


def update_category(headers: dict, cat_id: int, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    name = (body.get("name") or "").strip()
    cat_type = (body.get("type") or "").upper()
    if len(name) < 2 or cat_type not in VALID_CAT_TYPES:
        raise HttpError(400, "Dữ liệu danh mục không hợp lệ.")

    with get_db() as db:
        existing = db.fetchone("SELECT id FROM categories WHERE id = ?", (cat_id,))
        if not existing:
            raise HttpError(404, "Không tìm thấy danh mục.")
        db.execute("UPDATE categories SET name = ?, type = ? WHERE id = ?", (name, cat_type, cat_id))
        cat = db.fetchone("SELECT * FROM categories WHERE id = ?", (cat_id,))
        return {"category": cat}


def delete_category(headers: dict, cat_id: int) -> dict[str, Any]:
    require_admin(headers)
    with get_db() as db:
        count_row = db.fetchone("SELECT COUNT(*) AS cnt FROM products WHERE category_id = ?", (cat_id,))
        if count_row and int(count_row["cnt"]) > 0:
            raise HttpError(400, "Không thể xóa danh mục đang chứa sản phẩm.")
        db.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
        return {"message": "Đã xóa danh mục."}


def list_products(query: dict[str, list[str]]) -> dict[str, Any]:
    def _first(key: str) -> str:
        vals = query.get(key)
        return vals[0].strip() if vals and vals[0] else ""

    q = _first("q").lower()
    cat_id = _first("category_id")
    cat_type = _first("type").upper()
    ph_str = _first("ph")
    temp_str = _first("temp")
    temperament = _first("temperament").upper()
    max_size_str = _first("max_size")
    min_price_str = _first("min_price")
    max_price_str = _first("max_price")
    sort_by = _first("sort") or "id_asc"

    where_clauses = ["1=1"]
    params: list[Any] = []

    if q:
        where_clauses.append("(LOWER(p.name) LIKE ? OR LOWER(COALESCE(p.description, '')) LIKE ? OR LOWER(COALESCE(f.scientific_name, '')) LIKE ?)")
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])
    if cat_id.isdigit():
        where_clauses.append("p.category_id = ?")
        params.append(int(cat_id))
    if cat_type in VALID_CAT_TYPES:
        where_clauses.append("c.type = ?")
        params.append(cat_type)
    if ph_str:
        try:
            ph_val = float(ph_str)
            where_clauses.append("f.min_ph <= ? AND f.max_ph >= ?")
            params.extend([ph_val, ph_val])
        except ValueError:
            pass
    if temp_str:
        try:
            temp_val = float(temp_str)
            where_clauses.append("f.min_temp <= ? AND f.max_temp >= ?")
            params.extend([temp_val, temp_val])
        except ValueError:
            pass
    if temperament in VALID_TEMPERAMENTS:
        where_clauses.append("f.temperament = ?")
        params.append(temperament)
    if max_size_str:
        try:
            where_clauses.append("f.max_size_cm <= ?")
            params.append(int(max_size_str))
        except ValueError:
            pass
    if min_price_str:
        try:
            where_clauses.append("p.price >= ?")
            params.append(float(min_price_str))
        except ValueError:
            pass
    if max_price_str:
        try:
            where_clauses.append("p.price <= ?")
            params.append(float(max_price_str))
        except ValueError:
            pass

    order_map = {
        "price_asc": "p.price ASC",
        "price_desc": "p.price DESC",
        "name_asc": "p.name ASC",
        "stock_asc": "p.stock_quantity ASC",
        "rating_desc": "avg_rating DESC, p.id ASC",
        "id_desc": "p.id DESC",
        "id_asc": "p.id ASC",
    }
    order_sql = order_map.get(sort_by, "p.id ASC")

    sql = f"""
        SELECT p.id, p.category_id, p.name, p.price, p.stock_quantity, p.image_url, p.description,
               c.name AS category_name, c.type AS category_type,
               f.scientific_name, f.min_ph, f.max_ph, f.min_temp, f.max_temp, f.temperament, f.max_size_cm,
               COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
               COUNT(r.id) AS review_count
        FROM products p
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN fish_biological_profiles f ON f.product_id = p.id
        LEFT JOIN reviews r ON r.product_id = p.id
        WHERE {' AND '.join(where_clauses)}
        GROUP BY p.id, c.name, c.type, f.product_id
        ORDER BY {order_sql}
    """
    with get_db() as db:
        rows = db.fetchall(sql, params)
        return {"products": rows, "total": len(rows)}


def get_product_detail(product_id: int) -> dict[str, Any]:
    with get_db() as db:
        product = db.fetchone(
            """
            SELECT p.id, p.category_id, p.name, p.price, p.stock_quantity, p.image_url, p.description,
                   c.name AS category_name, c.type AS category_type,
                   f.scientific_name, f.min_ph, f.max_ph, f.min_temp, f.max_temp, f.temperament, f.max_size_cm
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN fish_biological_profiles f ON f.product_id = p.id
            WHERE p.id = ?
            """,
            (product_id,),
        )
        if not product:
            raise HttpError(404, "Không tìm thấy sản phẩm.")

        reviews = db.fetchall(
            """
            SELECT r.id, r.rating, r.comment, u.full_name AS user_name
            FROM reviews r
            JOIN users u ON u.id = r.user_id
            WHERE r.product_id = ?
            ORDER BY r.id DESC
            """,
            (product_id,),
        )
        avg_rating = round(sum(int(r["rating"]) for r in reviews) / len(reviews), 1) if reviews else 0.0

        compatibility_peers = []
        recommended_accessories = []
        if product.get("category_type") == "FISH":
            rules = db.fetchall(
                """
                SELECT cr.status, cr.reason,
                       CASE WHEN cr.species_a_id = ? THEN p2.id ELSE p1.id END AS peer_id,
                       CASE WHEN cr.species_a_id = ? THEN p2.name ELSE p1.name END AS peer_name,
                       CASE WHEN cr.species_a_id = ? THEN p2.image_url ELSE p1.image_url END AS peer_image_url
                FROM compatibility_rules cr
                JOIN products p1 ON p1.id = cr.species_a_id
                JOIN products p2 ON p2.id = cr.species_b_id
                WHERE cr.species_a_id = ? OR cr.species_b_id = ?
                ORDER BY cr.status ASC
                LIMIT 10
                """,
                (product_id, product_id, product_id, product_id, product_id),
            )
            compatibility_peers = rules
            comp = check_compatibility(db, [product_id])
            recommended_accessories = comp["recommended_accessories"]

        return {
            "product": product,
            "reviews": reviews,
            "avg_rating": avg_rating,
            "review_count": len(reviews),
            "compatibility_peers": compatibility_peers,
            "recommended_accessories": recommended_accessories,
        }


def _validate_bio(bio: dict[str, Any]) -> dict[str, Any]:
    sci = (bio.get("scientific_name") or "").strip()
    if len(sci) < 2:
        raise HttpError(400, "Tên khoa học không hợp lệ.")
    try:
        min_ph = float(bio["min_ph"])
        max_ph = float(bio["max_ph"])
        min_temp = float(bio["min_temp"])
        max_temp = float(bio["max_temp"])
        max_size_cm = int(bio["max_size_cm"])
    except (KeyError, TypeError, ValueError):
        raise HttpError(400, "Thông số sinh học (pH, nhiệt độ, kích thước) phải là số hợp lệ.")

    temperament = (bio.get("temperament") or "PEACEFUL").upper()
    if temperament not in VALID_TEMPERAMENTS:
        raise HttpError(400, "Tập tính phải là PEACEFUL, SEMI_AGGRESSIVE hoặc AGGRESSIVE.")
    if min_ph > max_ph or min_temp > max_temp or max_size_cm <= 0:
        raise HttpError(400, "Dải pH/nhiệt độ min phải <= max và kích thước phải > 0.")

    return {
        "scientific_name": sci,
        "min_ph": min_ph,
        "max_ph": max_ph,
        "min_temp": min_temp,
        "max_temp": max_temp,
        "temperament": temperament,
        "max_size_cm": max_size_cm,
    }


def create_product(headers: dict, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    name = (body.get("name") or "").strip()
    if len(name) < 2:
        raise HttpError(400, "Tên sản phẩm phải có ít nhất 2 ký tự.")
    try:
        category_id = int(body["category_id"])
        price = float(body["price"])
        stock_quantity = int(body["stock_quantity"])
    except (KeyError, TypeError, ValueError):
        raise HttpError(400, "Danh mục, giá bán và tồn kho không hợp lệ.")
    if price < 0 or stock_quantity < 0:
        raise HttpError(400, "Giá và tồn kho không được âm.")

    image_url = (body.get("image_url") or "/assets/images/fish-default.svg").strip()
    description = (body.get("description") or "").strip()
    bio_payload = body.get("biological_profile")

    with get_db() as db:
        cat = db.fetchone("SELECT * FROM categories WHERE id = ?", (category_id,))
        if not cat:
            raise HttpError(404, "Danh mục không tồn tại.")

        prod_id = db.insert(
            """
            INSERT INTO products (category_id, name, price, stock_quantity, image_url, description)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (category_id, name, price, stock_quantity, image_url, description),
        )

        if cat["type"] == "FISH" and bio_payload:
            bio = _validate_bio(bio_payload)
            db.execute(
                """
                INSERT INTO fish_biological_profiles
                    (product_id, scientific_name, min_ph, max_ph, min_temp, max_temp, temperament, max_size_cm)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prod_id,
                    bio["scientific_name"],
                    bio["min_ph"],
                    bio["max_ph"],
                    bio["min_temp"],
                    bio["max_temp"],
                    bio["temperament"],
                    bio["max_size_cm"],
                ),
            )

    return get_product_detail(prod_id)


def update_product(headers: dict, product_id: int, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    with get_db() as db:
        existing = db.fetchone("SELECT * FROM products WHERE id = ?", (product_id,))
        if not existing:
            raise HttpError(404, "Không tìm thấy sản phẩm.")

        name = (body.get("name") or existing["name"]).strip()
        category_id = int(body.get("category_id") or existing["category_id"])
        price = float(body.get("price") if body.get("price") is not None else existing["price"])
        stock_quantity = int(body.get("stock_quantity") if body.get("stock_quantity") is not None else existing["stock_quantity"])
        image_url = (body.get("image_url") or existing["image_url"] or "/assets/images/fish-default.svg").strip()
        description = body.get("description") if body.get("description") is not None else existing["description"]

        if price < 0 or stock_quantity < 0:
            raise HttpError(400, "Giá và tồn kho không được âm.")

        cat = db.fetchone("SELECT * FROM categories WHERE id = ?", (category_id,))
        if not cat:
            raise HttpError(404, "Danh mục không tồn tại.")

        db.execute(
            """
            UPDATE products
            SET category_id = ?, name = ?, price = ?, stock_quantity = ?, image_url = ?, description = ?
            WHERE id = ?
            """,
            (category_id, name, price, stock_quantity, image_url, description, product_id),
        )

        bio_payload = body.get("biological_profile")
        if cat["type"] == "FISH" and bio_payload:
            bio = _validate_bio(bio_payload)
            has_bio = db.fetchone("SELECT product_id FROM fish_biological_profiles WHERE product_id = ?", (product_id,))
            if has_bio:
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

    return get_product_detail(product_id)


def delete_product(headers: dict, product_id: int) -> dict[str, Any]:
    require_admin(headers)
    with get_db() as db:
        used = db.fetchone("SELECT COUNT(*) AS cnt FROM order_items WHERE product_id = ?", (product_id,))
        if used and int(used["cnt"]) > 0:
            raise HttpError(400, "Sản phẩm đã có trong đơn hàng lịch sử, hãy đặt tồn kho về 0 thay vì xóa.")
        db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return {"message": "Đã xóa sản phẩm."}


def add_review(headers: dict, product_id: int, body: dict[str, Any]) -> dict[str, Any]:
    user = require_auth(headers)
    try:
        rating = int(body.get("rating", 5))
    except (TypeError, ValueError):
        raise HttpError(400, "Điểm đánh giá không hợp lệ.")
    if rating < 1 or rating > 5:
        raise HttpError(400, "Điểm đánh giá phải từ 1 đến 5 sao.")
    comment = (body.get("comment") or "").strip()
    if len(comment) < 3:
        raise HttpError(400, "Vui lòng nhập nội dung đánh giá (tối thiểu 3 ký tự).")

    with get_db() as db:
        prod = db.fetchone("SELECT id FROM products WHERE id = ?", (product_id,))
        if not prod:
            raise HttpError(404, "Không tìm thấy sản phẩm.")
        rev_id = db.insert(
            "INSERT INTO reviews (user_id, product_id, rating, comment) VALUES (?, ?, ?, ?)",
            (int(user["id"]), product_id, rating, comment),
        )
        review = db.fetchone(
            """
            SELECT r.id, r.rating, r.comment, u.full_name AS user_name
            FROM reviews r JOIN users u ON u.id = r.user_id WHERE r.id = ?
            """,
            (rev_id,),
        )
        return {"review": review, "message": "Cảm ơn bạn đã gửi đánh giá!"}
