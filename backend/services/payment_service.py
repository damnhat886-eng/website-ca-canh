import hashlib
import hmac
from datetime import datetime, timezone
from typing import Any

from backend import config
from backend.db import DatabaseWrapper
from backend.middleware.auth import HttpError
from backend.services.compatibility_engine import check_compatibility

VALID_PAYMENT_METHODS = ("COD", "VNPAY", "MOMO")
VALID_ORDER_STATUSES = ("PENDING", "CONFIRMED", "SHIPPING", "COMPLETED", "CANCELLED")
VALID_PAYMENT_STATUSES = ("UNPAID", "PAID", "FAILED", "REFUNDED")


def generate_sandbox_signature(order_id: int, amount: float, method: str) -> str:
    raw = f"{order_id}|{amount:.2f}|{method}".encode("utf-8")
    return hmac.new(config.JWT_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()[:16].upper()


def create_order_atomic(
    db: DatabaseWrapper,
    user_id: int,
    items: list[dict[str, Any]],
    shipping_address: str,
    payment_method: str,
) -> dict[str, Any]:
    if not items:
        raise HttpError(400, "Giỏ hàng trống, không thể tạo đơn hàng.")
    if not shipping_address or len(shipping_address.strip()) < 6:
        raise HttpError(400, "Vui lòng nhập địa chỉ giao hàng đầy đủ.")
    method = (payment_method or "COD").upper()
    if method not in VALID_PAYMENT_METHODS:
        raise HttpError(400, f"Phương thức thanh toán không hợp lệ ({', '.join(VALID_PAYMENT_METHODS)}).")

    # Merge duplicate product_ids in cart
    merged_qty: dict[int, int] = {}
    for item in items:
        try:
            pid = int(item["product_id"])
            qty = int(item["quantity"])
        except (KeyError, TypeError, ValueError):
            raise HttpError(400, "Dữ liệu sản phẩm trong giỏ hàng không hợp lệ.")
        if qty <= 0:
            raise HttpError(400, "Số lượng sản phẩm phải lớn hơn 0.")
        merged_qty[pid] = merged_qty.get(pid, 0) + qty

    product_ids = list(merged_qty.keys())
    placeholders = ",".join("?" for _ in product_ids)
    products = db.fetchall(
        f"SELECT id, name, price, stock_quantity FROM products WHERE id IN ({placeholders})",
        product_ids,
    )
    prod_map = {int(p["id"]): p for p in products}

    if len(prod_map) != len(product_ids):
        raise HttpError(404, "Một hoặc nhiều sản phẩm trong giỏ hàng không còn tồn tại.")

    total_amount = 0.0
    for pid, qty in merged_qty.items():
        prod = prod_map[pid]
        if int(prod["stock_quantity"]) < qty:
            raise HttpError(
                400,
                f"Sản phẩm '{prod['name']}' chỉ còn {prod['stock_quantity']} trong kho (yêu cầu {qty}).",
            )
        total_amount += float(prod["price"]) * qty

    total_amount = round(total_amount, 2)
    compatibility_report = check_compatibility(db, product_ids)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    order_id = db.insert(
        """
        INSERT INTO orders (user_id, total_amount, shipping_address, payment_method, payment_status, order_status, created_at)
        VALUES (?, ?, ?, ?, 'UNPAID', 'PENDING', ?)
        """,
        (user_id, total_amount, shipping_address.strip(), method, now_iso),
    )

    for pid, qty in merged_qty.items():
        unit_price = float(prod_map[pid]["price"])
        db.insert(
            """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price)
            VALUES (?, ?, ?, ?)
            """,
            (order_id, pid, qty, unit_price),
        )
        db.execute(
            "UPDATE products SET stock_quantity = stock_quantity - ? WHERE id = ?",
            (qty, pid),
        )

    payment_info = None
    if method in ("VNPAY", "MOMO"):
        txn_ref = f"{method}{order_id:06d}"
        sig = generate_sandbox_signature(order_id, total_amount, method)
        payment_info = {
            "gateway": method,
            "txn_ref": txn_ref,
            "amount": total_amount,
            "signature": sig,
            "sandbox_url": f"#/payment-sandbox?orderId={order_id}&method={method}&amount={int(total_amount)}&ref={txn_ref}&sig={sig}",
        }

    order = db.fetchone("SELECT * FROM orders WHERE id = ?", (order_id,))
    return {
        "order": order,
        "payment": payment_info,
        "compatibility_summary": {
            "overall_status": compatibility_report["overall_status"],
            "summary": compatibility_report["summary"],
        },
    }


def process_sandbox_payment(
    db: DatabaseWrapper,
    order_id: int,
    user: dict[str, Any],
    action: str,
) -> dict[str, Any]:
    order = db.fetchone("SELECT * FROM orders WHERE id = ?", (order_id,))
    if not order:
        raise HttpError(404, "Không tìm thấy đơn hàng.")
    if user["role"] != "ADMIN" and int(order["user_id"]) != int(user["id"]):
        raise HttpError(403, "Bạn không có quyền thao tác với đơn hàng này.")
    if order["payment_method"] == "COD":
        raise HttpError(400, "Đơn hàng thanh toán COD không sử dụng cổng thanh toán trực tuyến.")

    act = (action or "").upper()
    if act == "SUCCESS":
        if order["payment_status"] == "PAID":
            return {"order": order, "message": "Đơn hàng đã được thanh toán trước đó."}
        next_order_status = "CONFIRMED" if order["order_status"] == "PENDING" else order["order_status"]
        db.execute(
            "UPDATE orders SET payment_status = 'PAID', order_status = ? WHERE id = ?",
            (next_order_status, order_id),
        )
        updated = db.fetchone("SELECT * FROM orders WHERE id = ?", (order_id,))
        return {"order": updated, "message": f"Thanh toán {order['payment_method']} Sandbox thành công!"}
    elif act == "FAIL":
        db.execute(
            "UPDATE orders SET payment_status = 'FAILED' WHERE id = ?",
            (order_id,),
        )
        updated = db.fetchone("SELECT * FROM orders WHERE id = ?", (order_id,))
        return {"order": updated, "message": "Giao dịch thanh toán thất bại hoặc đã bị hủy bởi người dùng."}
    else:
        raise HttpError(400, "Hành động sandbox phải là SUCCESS hoặc FAIL.")


def update_order_status_admin(
    db: DatabaseWrapper,
    order_id: int,
    new_order_status: str,
    new_payment_status: str | None = None,
) -> dict[str, Any]:
    order = db.fetchone("SELECT * FROM orders WHERE id = ?", (order_id,))
    if not order:
        raise HttpError(404, "Không tìm thấy đơn hàng.")

    next_status = (new_order_status or order["order_status"]).upper()
    if next_status not in VALID_ORDER_STATUSES:
        raise HttpError(400, "Trạng thái đơn hàng không hợp lệ.")

    next_pay = (new_payment_status or order["payment_status"]).upper()
    if next_pay not in VALID_PAYMENT_STATUSES:
        raise HttpError(400, "Trạng thái thanh toán không hợp lệ.")

    # Restore stock once if transitioning into CANCELLED from non-cancelled
    if next_status == "CANCELLED" and order["order_status"] != "CANCELLED":
        items = db.fetchall("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,))
        for it in items:
            db.execute(
                "UPDATE products SET stock_quantity = stock_quantity + ? WHERE id = ?",
                (int(it["quantity"]), int(it["product_id"])),
            )
        if order["payment_status"] == "PAID" and new_payment_status is None:
            next_pay = "REFUNDED"

    # COD orders automatically become PAID when COMPLETED
    if next_status == "COMPLETED" and order["payment_method"] == "COD" and new_payment_status is None:
        next_pay = "PAID"

    db.execute(
        "UPDATE orders SET order_status = ?, payment_status = ? WHERE id = ?",
        (next_status, next_pay, order_id),
    )
    return db.fetchone("SELECT * FROM orders WHERE id = ?", (order_id,))
