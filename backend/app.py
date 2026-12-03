import json
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, urlparse

# Ensure project root is on sys.path when invoked as `python backend/app.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import config
from backend.controllers import (
    auth_controller,
    catalog_controller,
    compatibility_controller,
    order_controller,
)
from backend.db import init_schema
from backend.middleware.auth import HttpError
from database.seed import seed_if_empty

mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

_INITIALIZED = False


def ensure_initialized() -> None:
    global _INITIALIZED
    if _INITIALIZED:
        return
    init_schema()
    if config.AUTO_SEED:
        seed_if_empty(force=False)
    _INITIALIZED = True


def _json_response(status: int, payload: Any) -> tuple[int, dict[str, str], bytes]:
    body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Access-Control-Allow-Origin": config.CORS_ORIGIN,
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
    }
    return status, headers, body


def _read_static_file(rel_path: str) -> Optional[tuple[int, dict[str, str], bytes]]:
    clean = rel_path.lstrip("/") or "index.html"
    frontend_root = config.FRONTEND_DIR.resolve()
    target = (frontend_root / clean).resolve()

    if not str(target).startswith(str(frontend_root)):
        return None
    if not target.exists() or target.is_dir():
        if not clean.startswith(("api/", "assets/", "css/", "js/")):
            target = frontend_root / "index.html"
        else:
            return None

    if not target.exists():
        return None

    mime, _ = mimetypes.guess_type(str(target))
    content_type = mime or "application/octet-stream"
    if content_type.startswith("text/") or content_type in ("application/javascript", "image/svg+xml"):
        content_type += "; charset=utf-8"

    return 200, {"Content-Type": content_type, "Cache-Control": "no-cache"}, target.read_bytes()


def handle_request(
    method: str,
    raw_path: str,
    headers: dict[str, str],
    raw_body: bytes,
) -> tuple[int, dict[str, str], bytes]:
    ensure_initialized()

    parsed = urlparse(raw_path)
    path = parsed.path
    query = parse_qs(parsed.query)

    if method == "OPTIONS":
        return _json_response(204, {})

    if not path.startswith("/api"):
        static_res = _read_static_file(path)
        if static_res:
            return static_res
        return _json_response(404, {"error": "Không tìm thấy tài nguyên."})

    body: dict[str, Any] = {}
    if raw_body:
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except Exception:
            return _json_response(400, {"error": "Dữ liệu JSON không hợp lệ."})

    try:
        # Health
        if method == "GET" and path == "/api/health":
            return _json_response(200, {"status": "ok", "service": "AquaBioShop API"})

        # UC01: Auth & Users
        if method == "POST" and path == "/api/auth/register":
            return _json_response(201, auth_controller.register(body))
        if method == "POST" and path == "/api/auth/login":
            return _json_response(200, auth_controller.login(body))
        if method == "GET" and path == "/api/auth/me":
            return _json_response(200, auth_controller.get_me(headers))
        if method == "PUT" and path == "/api/auth/profile":
            return _json_response(200, auth_controller.update_profile(headers, body))
        if method == "GET" and path == "/api/admin/users":
            return _json_response(200, auth_controller.list_users_admin(headers))

        # UC02 & UC04: Categories & Products
        if method == "GET" and path == "/api/categories":
            return _json_response(200, catalog_controller.list_categories())
        if method == "POST" and path == "/api/categories":
            return _json_response(201, catalog_controller.create_category(headers, body))
        m = re.fullmatch(r"/api/categories/(\d+)", path)
        if m:
            cid = int(m.group(1))
            if method == "PUT":
                return _json_response(200, catalog_controller.update_category(headers, cid, body))
            if method == "DELETE":
                return _json_response(200, catalog_controller.delete_category(headers, cid))

        if method == "GET" and path == "/api/products":
            return _json_response(200, catalog_controller.list_products(query))
        if method == "POST" and path == "/api/products":
            return _json_response(201, catalog_controller.create_product(headers, body))
        m = re.fullmatch(r"/api/products/(\d+)", path)
        if m:
            pid = int(m.group(1))
            if method == "GET":
                return _json_response(200, catalog_controller.get_product_detail(pid))
            if method == "PUT":
                return _json_response(200, catalog_controller.update_product(headers, pid, body))
            if method == "DELETE":
                return _json_response(200, catalog_controller.delete_product(headers, pid))

        m = re.fullmatch(r"/api/products/(\d+)/reviews", path)
        if m and method == "POST":
            return _json_response(201, catalog_controller.add_review(headers, int(m.group(1)), body))

        # UC03 & UC04: Compatibility Engine, Chatbot Advisor & Biological Profiles
        if method == "POST" and path == "/api/chat":
            return _json_response(200, compatibility_controller.chat(body))
        if method == "POST" and path == "/api/compatibility/check":
            return _json_response(200, compatibility_controller.check(body))
        if method == "GET" and path == "/api/compatibility/rules":
            return _json_response(200, compatibility_controller.list_rules(query))
        if method == "POST" and path == "/api/compatibility/rules":
            return _json_response(201, compatibility_controller.upsert_rule(headers, body))
        m = re.fullmatch(r"/api/compatibility/rules/(\d+)", path)
        if m and method == "DELETE":
            return _json_response(200, compatibility_controller.delete_rule(headers, int(m.group(1))))
        m = re.fullmatch(r"/api/admin/biological-profiles/(\d+)", path)
        if m and method == "PUT":
            return _json_response(200, compatibility_controller.update_biological_profile(headers, int(m.group(1)), body))

        # UC05 & UC06: Orders, Sandbox Payment & Admin Analytics
        if method == "POST" and path == "/api/orders":
            return _json_response(201, order_controller.create_order(headers, body))
        if method == "GET" and path == "/api/orders/my":
            return _json_response(200, order_controller.list_my_orders(headers))
        m = re.fullmatch(r"/api/orders/(\d+)", path)
        if m and method == "GET":
            return _json_response(200, order_controller.get_order_detail(headers, int(m.group(1))))

        if method == "POST" and path == "/api/payments/sandbox/callback":
            return _json_response(200, order_controller.sandbox_callback(headers, body))

        if method == "GET" and path == "/api/admin/orders":
            return _json_response(200, order_controller.list_orders_admin(headers, query))
        m = re.fullmatch(r"/api/admin/orders/(\d+)/status", path)
        if m and method in ("PATCH", "PUT"):
            return _json_response(200, order_controller.update_order_status(headers, int(m.group(1)), body))
        if method == "GET" and path == "/api/admin/stats":
            return _json_response(200, order_controller.get_admin_stats(headers))

        return _json_response(404, {"error": f"Không tìm thấy endpoint {method} {path}."})

    except HttpError as err:
        resp: dict[str, Any] = {"error": err.message}
        if err.details:
            resp["details"] = err.details
        return _json_response(err.status_code, resp)
    except Exception as exc:
        return _json_response(500, {"error": f"Lỗi máy chủ nội bộ: {exc}"})


class AquaRequestHandler(BaseHTTPRequestHandler):
    def _handle(self, method: str) -> None:
        content_len = int(self.headers.get("Content-Length") or "0")
        raw_body = self.rfile.read(content_len) if content_len > 0 else b""
        hdrs = {k: v for k, v in self.headers.items()}
        status, resp_headers, data = handle_request(method, self.path, hdrs, raw_body)
        self.send_response(status)
        for k, v in resp_headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def do_PATCH(self) -> None:
        self._handle("PATCH")

    def do_DELETE(self) -> None:
        self._handle("DELETE")

    def do_OPTIONS(self) -> None:
        self._handle("OPTIONS")

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise server logs
        print(f"[HTTP] {self.address_string()} - {format % args}")


def application(environ: dict, start_response: Callable) -> list[bytes]:
    """WSGI application entry point for Gunicorn / Cloud deployment."""
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")
    qs = environ.get("QUERY_STRING", "")
    raw_path = f"{path}?{qs}" if qs else path

    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    raw_body = environ["wsgi.input"].read(length) if length > 0 else b""

    headers: dict[str, str] = {}
    for k, v in environ.items():
        if k.startswith("HTTP_"):
            hname = k[5:].replace("_", "-").title()
            headers[hname] = v

    status_code, resp_headers, data = handle_request(method, raw_path, headers, raw_body)
    reason_map = {
        200: "200 OK",
        201: "201 Created",
        204: "204 No Content",
        400: "400 Bad Request",
        401: "401 Unauthorized",
        403: "403 Forbidden",
        404: "404 Not Found",
        409: "409 Conflict",
        500: "500 Internal Server Error",
    }
    start_response(reason_map.get(status_code, f"{status_code} OK"), list(resp_headers.items()))
    return [data]


if __name__ == "__main__":
    ensure_initialized()
    server = ThreadingHTTPServer((config.HOST, config.PORT), AquaRequestHandler)
    print(f"AquaBioShop running at http://127.0.0.1:{config.PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
