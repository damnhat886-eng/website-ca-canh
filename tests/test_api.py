import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import app as backend_app
from backend import config
from database.seed import seed_if_empty


class AquaBioShopApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        config.SQLITE_PATH = str(Path(cls._tmp.name) / "test_aquabio.sqlite")
        config.AUTO_SEED = True
        backend_app._INITIALIZED = False
        cls.seed_info = seed_if_empty(force=True)
        backend_app.ensure_initialized()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _call(self, method: str, path: str, body=None, token: str = "") -> tuple[int, dict]:
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        raw = json.dumps(body).encode("utf-8") if body is not None else b""
        status, _, data = backend_app.handle_request(method, path, headers, raw)
        return status, json.loads(data.decode("utf-8"))

    def _login(self, email: str, password: str) -> str:
        status, res = self._call("POST", "/api/auth/login", {"email": email, "password": password})
        self.assertEqual(status, 200, res)
        return res["token"]

    def test_01_pi42_seed_volumes(self) -> None:
        """Verify PI 4.2 minimum test data counts: >=50 products, >=100 rules, >=100 users+orders+reviews."""
        self.assertGreaterEqual(self.seed_info["products"], 50)
        self.assertGreaterEqual(self.seed_info["rules"], 100)
        total_activity = self.seed_info["users"] + self.seed_info["orders"] + self.seed_info["reviews"]
        self.assertGreaterEqual(total_activity, 100)

    def test_02_auth_rbac_and_registration(self) -> None:
        # Register new customer
        status, reg = self._call(
            "POST",
            "/api/auth/register",
            {
                "full_name": "Kiểm Thử Viên",
                "email": "tester@aquabio.vn",
                "password": "Password123",
                "phone": "0912345678",
                "address": "Thái Nguyên",
            },
        )
        self.assertEqual(status, 201, reg)
        cust_token = reg["token"]
        self.assertEqual(reg["user"]["role"], "CUSTOMER")

        # Customer forbidden from admin stats
        status, _ = self._call("GET", "/api/admin/stats", token=cust_token)
        self.assertEqual(status, 403)

        # Admin allowed on admin stats
        admin_token = self._login("admin@aquabio.vn", "Admin@123")
        status, stats = self._call("GET", "/api/admin/stats", token=admin_token)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(stats["counts"]["total_products"], 50)
        self.assertGreaterEqual(stats["counts"]["total_rules"], 100)

    def test_03_biological_filtering_uc04(self) -> None:
        # Filter fish compatible with cold water 18C & pH 7.2 (should include Goldfish/Koi, exclude Discus)
        status, res = self._call("GET", "/api/products?type=FISH&ph=7.2&temp=18")
        self.assertEqual(status, 200)
        names = [p["name"] for p in res["products"]]
        self.assertTrue(any("Oranda" in n or "Koi" in n for n in names))
        self.assertFalse(any("Cá Dĩa" in n for n in names))

    def test_04_compatibility_engine_conflict_and_accessories(self) -> None:
        # Find Oscar and Neon Tetra IDs
        _, fish_res = self._call("GET", "/api/products?type=FISH")
        fishes = {p["name"]: p["id"] for p in fish_res["products"]}
        neon_id = next(pid for name, pid in fishes.items() if "Neon Tetra" in name)
        oscar_id = next(pid for name, pid in fishes.items() if "Oscar" in name)
        rummy_id = next(pid for name, pid in fishes.items() if "Sóc Đầu Đỏ" in name)

        # Incompatible pair: Oscar + Neon
        status, bad = self._call("POST", "/api/compatibility/check", {"product_ids": [neon_id, oscar_id]})
        self.assertEqual(status, 200)
        self.assertEqual(bad["overall_status"], "INCOMPATIBLE")
        self.assertGreater(len(bad["recommended_accessories"]), 0)

        # Compatible pair: Neon + Rummy Nose
        status, good = self._call("POST", "/api/compatibility/check", {"product_ids": [neon_id, rummy_id]})
        self.assertEqual(status, 200)
        self.assertEqual(good["overall_status"], "COMPATIBLE")
        self.assertTrue(good["safe_ph_range"]["valid"])
        self.assertTrue(good["safe_temp_range"]["valid"])

    def test_05_order_stock_deduction_and_sandbox_payment_uc05_uc06(self) -> None:
        cust_token = self._login("nhat.dam@aquabio.vn", "123456")
        admin_token = self._login("admin@aquabio.vn", "Admin@123")

        _, prod_res = self._call("GET", "/api/products?type=FISH")
        fish = prod_res["products"][0]
        initial_stock = int(fish["stock_quantity"])

        # Place VNPAY order for 2 units
        status, order_res = self._call(
            "POST",
            "/api/orders",
            {
                "items": [{"product_id": fish["id"], "quantity": 2}],
                "shipping_address": "Số 10 Z115, TP. Thái Nguyên",
                "payment_method": "VNPAY",
            },
            token=cust_token,
        )
        self.assertEqual(status, 201, order_res)
        order_id = order_res["order"]["id"]
        self.assertIsNotNone(order_res["payment"])

        # Verify stock deducted
        _, detail = self._call("GET", f"/api/products/{fish['id']}")
        self.assertEqual(int(detail["product"]["stock_quantity"]), initial_stock - 2)

        # Simulate VNPAY Sandbox success callback
        status, pay_res = self._call(
            "POST",
            "/api/payments/sandbox/callback",
            {"order_id": order_id, "action": "SUCCESS"},
            token=cust_token,
        )
        self.assertEqual(status, 200, pay_res)
        self.assertEqual(pay_res["order"]["payment_status"], "PAID")
        self.assertEqual(pay_res["order"]["order_status"], "CONFIRMED")

        # Admin cancels order -> restores stock & marks REFUNDED
        status, upd = self._call(
            "PATCH",
            f"/api/admin/orders/{order_id}/status",
            {"order_status": "CANCELLED"},
            token=admin_token,
        )
        self.assertEqual(status, 200, upd)
        self.assertEqual(upd["order"]["payment_status"], "REFUNDED")

        _, detail_after = self._call("GET", f"/api/products/{fish['id']}")
        self.assertEqual(int(detail_after["product"]["stock_quantity"]), initial_stock)

    def test_06_admin_matrix_and_profile_crud_uc03(self) -> None:
        admin_token = self._login("admin@aquabio.vn", "Admin@123")
        _, fish_res = self._call("GET", "/api/products?type=FISH")
        f1 = fish_res["products"][2]
        f2 = fish_res["products"][3]

        status, rule_res = self._call(
            "POST",
            "/api/compatibility/rules",
            {
                "species_a_id": f1["id"],
                "species_b_id": f2["id"],
                "status": "COMPATIBLE",
                "reason": "Kiểm thử cập nhật quy tắc tương thích từ Admin.",
            },
            token=admin_token,
        )
        self.assertEqual(status, 201, rule_res)
        self.assertEqual(rule_res["rule"]["status"], "COMPATIBLE")

    def test_07_frontend_static_assets_served(self) -> None:
        status, hdrs, data = backend_app.handle_request("GET", "/", {}, b"")
        self.assertEqual(status, 200)
        self.assertIn(b"AquaBioShop", data)
        self.assertIn("text/html", hdrs["Content-Type"])

        status_js, _, data_js = backend_app.handle_request("GET", "/js/chatbot.js", {}, b"")
        self.assertEqual(status_js, 200)
        self.assertIn(b"initChatbot", data_js)

    def test_08_chatbot_advisor_queries(self) -> None:
        # 1. Water parameter recommendation
        status, water_res = self._call("POST", "/api/chat", {"message": "Bể pH 6.8, nhiệt độ 25°C nuôi cá gì hiền lành?"})
        self.assertEqual(status, 200)
        self.assertGreater(len(water_res["products"]), 0)

        # 2. Pairwise conflict query (Betta vs Guppy)
        status, conflict_res = self._call("POST", "/api/chat", {"message": "Cá Betta nuôi chung với Bảy Màu được không?"})
        self.assertEqual(status, 200)
        self.assertIsNotNone(conflict_res["compatibility"])
        self.assertEqual(conflict_res["compatibility"]["overall_status"], "INCOMPATIBLE")

        # 3. Pairwise compatible query (Discus vs Rummy Nose)
        status, ok_res = self._call("POST", "/api/chat", {"message": "Cá Dĩa nuôi chung với Sóc Đầu Đỏ hợp không?"})
        self.assertEqual(status, 200)
        self.assertEqual(ok_res["compatibility"]["overall_status"], "COMPATIBLE")

        # 4. Accessory suggestion
        status, acc_res = self._call("POST", "/api/chat", {"message": "Gợi ý phụ kiện lọc và khử clo cho bể mới"})
        self.assertEqual(status, 200)
        self.assertGreater(len(acc_res["products"]), 0)

        # 5. Tank dimension stocking estimate (55x45x40 -> 99L)
        status, tank_res = self._call("POST", "/api/chat", {"message": "bể t có kích thước 55x45x40 thì nuôi được bao nhiêu con cá vàng"})
        self.assertEqual(status, 200)
        self.assertIn("99.0 lít", tank_res["reply"])
        self.assertIn("2–3 con", tank_res["reply"])


if __name__ == "__main__":
    unittest.main()
