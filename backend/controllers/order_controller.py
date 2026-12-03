from typing import Any

from backend.db import get_db
from backend.middleware.auth import HttpError, require_admin, require_auth
from backend.services.payment_service import (
    create_order_atomic,
    process_sandbox_payment,
    update_order_status_admin,
)


def create_order(headers: dict, body: dict[str, Any]) -> dict[str, Any]:
    user = require_auth(headers)
    items = body.get("items") or []
    shipping_address = body.get("shipping_address") or ""
    payment_method = body.get("payment_method") or "COD"
    with get_db() as db:
        return create_order_atomic(
            db,
            user_id=int(user["id"]),
            items=items,
            shipping_address=shipping_address,
            payment_method=payment_method,
        )


def list_my_orders(headers: dict) -> dict[str, Any]:
    user = require_auth(headers)
    with get_db() as db:
        orders = db.fetchall(
            """
            SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC
            """,
            (int(user["id"]),),
        )
        for o in orders:
            o["items"] = db.fetchall(
                """
                SELECT oi.id, oi.product_id, oi.quantity, oi.unit_price, p.name AS product_name, p.image_url
                FROM order_items oi
                JOIN products p ON p.id = oi.product_id
                WHERE oi.order_id = ?
                """,
                (int(o["id"]),),
            )
        return {"orders": orders}


def get_order_detail(headers: dict, order_id: int) -> dict[str, Any]:
    user = require_auth(headers)
    with get_db() as db:
        order = db.fetchone(
            """
            SELECT o.*, u.full_name AS customer_name, u.email AS customer_email, u.phone AS customer_phone
            FROM orders o
            JOIN users u ON u.id = o.user_id
            WHERE o.id = ?
            """,
            (order_id,),
        )
        if not order:
            raise HttpError(404, "Không tìm thấy đơn hàng.")
        if user["role"] != "ADMIN" and int(order["user_id"]) != int(user["id"]):
            raise HttpError(403, "Bạn không có quyền xem đơn hàng này.")
        order["items"] = db.fetchall(
            """
            SELECT oi.*, p.name AS product_name, p.image_url
            FROM order_items oi
            JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order_id,),
        )
        return {"order": order}


def sandbox_callback(headers: dict, body: dict[str, Any]) -> dict[str, Any]:
    user = require_auth(headers)
    try:
        order_id = int(body["order_id"])
    except (KeyError, TypeError, ValueError):
        raise HttpError(400, "Mã đơn hàng không hợp lệ.")
    action = body.get("action") or ""
    with get_db() as db:
        return process_sandbox_payment(db, order_id=order_id, user=user, action=action)


def list_orders_admin(headers: dict, query: dict[str, list[str]]) -> dict[str, Any]:
    require_admin(headers)
    status = query.get("status", [""])[0].strip().upper()
    where = "1=1"
    params: list[Any] = []
    if status:
        where = "o.order_status = ?"
        params.append(status)

    with get_db() as db:
        orders = db.fetchall(
            f"""
            SELECT o.*, u.full_name AS customer_name, u.email AS customer_email, u.phone AS customer_phone
            FROM orders o
            JOIN users u ON u.id = o.user_id
            WHERE {where}
            ORDER BY o.id DESC
            """,
            params,
        )
        for o in orders:
            o["items"] = db.fetchall(
                """
                SELECT oi.product_id, oi.quantity, oi.unit_price, p.name AS product_name
                FROM order_items oi
                JOIN products p ON p.id = oi.product_id
                WHERE oi.order_id = ?
                """,
                (int(o["id"]),),
            )
        return {"orders": orders}


def update_order_status(headers: dict, order_id: int, body: dict[str, Any]) -> dict[str, Any]:
    require_admin(headers)
    order_status = body.get("order_status") or ""
    payment_status = body.get("payment_status")
    with get_db() as db:
        updated = update_order_status_admin(db, order_id, order_status, payment_status)
        return {"order": updated, "message": "Cập nhật trạng thái đơn hàng thành công."}


def get_admin_stats(headers: dict) -> dict[str, Any]:
    require_admin(headers)
    with get_db() as db:
        summary = db.fetchone(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(CASE WHEN order_status <> 'CANCELLED' THEN total_amount ELSE 0 END), 0) AS total_revenue,
                COALESCE(SUM(CASE WHEN payment_status = 'PAID' AND order_status <> 'CANCELLED' THEN total_amount ELSE 0 END), 0) AS paid_revenue,
                SUM(CASE WHEN order_status = 'PENDING' THEN 1 ELSE 0 END) AS pending_orders,
                SUM(CASE WHEN order_status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed_orders
            FROM orders
            """
        )
        counts = db.fetchone(
            """
            SELECT
                (SELECT COUNT(*) FROM products) AS total_products,
                (SELECT COUNT(*) FROM products p JOIN categories c ON c.id = p.category_id WHERE c.type = 'FISH') AS total_fish_species,
                (SELECT COALESCE(SUM(p.stock_quantity), 0) FROM products p JOIN categories c ON c.id = p.category_id WHERE c.type = 'FISH') AS total_live_fish_stock,
                (SELECT COUNT(*) FROM compatibility_rules) AS total_rules,
                (SELECT COUNT(*) FROM users WHERE role = 'CUSTOMER') AS total_customers,
                (SELECT COUNT(*) FROM reviews) AS total_reviews
            """
        )
        monthly_revenue = db.fetchall(
            """
            SELECT SUBSTR(CAST(created_at AS TEXT), 1, 7) AS month,
                   COUNT(*) AS order_count,
                   COALESCE(SUM(total_amount), 0) AS revenue
            FROM orders
            WHERE order_status <> 'CANCELLED'
            GROUP BY SUBSTR(CAST(created_at AS TEXT), 1, 7)
            ORDER BY month ASC
            LIMIT 12
            """
        )
        low_stock_fish = db.fetchall(
            """
            SELECT p.id, p.name, p.stock_quantity, p.price, c.name AS category_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE c.type = 'FISH' AND p.stock_quantity <= 15
            ORDER BY p.stock_quantity ASC
            LIMIT 10
            """
        )
        top_products = db.fetchall(
            """
            SELECT p.id, p.name, c.type AS category_type,
                   SUM(oi.quantity) AS units_sold,
                   SUM(oi.quantity * oi.unit_price) AS revenue
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            JOIN products p ON p.id = oi.product_id
            JOIN categories c ON c.id = p.category_id
            WHERE o.order_status <> 'CANCELLED'
            GROUP BY p.id, p.name, c.type
            ORDER BY units_sold DESC
            LIMIT 8
            """
        )
        status_breakdown = db.fetchall(
            """
            SELECT order_status, COUNT(*) AS count
            FROM orders
            GROUP BY order_status
            """
        )

        return {
            "summary": summary,
            "counts": counts,
            "monthly_revenue": monthly_revenue,
            "low_stock_fish": low_stock_fish,
            "top_products": top_products,
            "status_breakdown": status_breakdown,
        }
