# AquaBioShop — Website Kinh doanh Cá cảnh & Tư vấn Tương thích Sinh học

Đề tài **H01**: *Xây dựng Website kinh doanh cá cảnh tích hợp mô hình gợi ý sản phẩm theo điều kiện môi trường nuôi* (Đồ án / Khóa luận tốt nghiệp - ICTU).

## Kiến trúc hệ thống (3-Tier Architecture)

1. **Client Tier (Frontend Web SPA)**:
   - **Giao diện Khách hàng**: Trang chủ, Tìm kiếm & Lọc theo thông số nước (`pH`, `Nhiệt độ`, `Tập tính`, `Kích thước`), Chi tiết sản phẩm kèm hồ sơ sinh học, Công cụ Kiểm tra độ tương thích cá & Gợi ý phụ kiện, Giỏ hàng (tự động cảnh báo xung khắc), Thanh toán (COD / VNPay Sandbox / MoMo Sandbox), Lịch sử đơn hàng & Đánh giá.
   - **Giao diện Quản trị viên**: Thống kê doanh thu & tồn kho cá sống, Quản lý danh mục & sản phẩm, Cập nhật thông số sinh học loài cá, Thiết lập ma trận quy tắc tương thích, Duyệt & cập nhật trạng thái đơn hàng.
2. **Application Server Tier (Backend REST API — Python)**:
   - **Auth & RBAC Middleware**: Mã hóa mật khẩu (`PBKDF2-SHA256`), xác thực JWT (`HMAC-SHA256`), phân quyền `GUEST` / `CUSTOMER` / `ADMIN`.
   - **Product & Catalog Controller**: Quản lý danh mục, sản phẩm, bộ lọc sinh học và đánh giá.
   - **Compatibility Engine**: Kiểm tra xung khắc dựa trên `compatibility_rules` + phân tích giao thoa `fish_biological_profiles` (dải pH, dải nhiệt độ, tập tính, chênh lệch kích thước) và gợi ý phụ kiện thủy sinh đi kèm.
   - **Order & Payment Service**: Kiểm tra tồn kho, tạo đơn hàng giao dịch nguyên tử (atomic stock deduction), tích hợp cổng thanh toán mô phỏng VNPay / MoMo Sandbox.
3. **Data & External Services Tier**:
   - **Cơ sở dữ liệu Quan hệ**: Chuẩn hóa 8 bảng (`users`, `categories`, `products`, `fish_biological_profiles`, `compatibility_rules`, `orders`, `order_items`, `reviews`) hỗ trợ SQLite (local mặc định) và PostgreSQL / MySQL (qua `database/schema_*.sql` hoặc `DATABASE_URL`).
   - **Cổng thanh toán**: VNPay Sandbox & MoMo Sandbox.

## Cấu trúc thư mục

```text
aquarium-shop/
├── backend/
│   ├── app.py                     # Entry point (HTTP Server local + WSGI cho Gunicorn)
│   ├── config.py                  # Cấu hình biến môi trường
│   ├── db.py                      # Database connector (SQLite local / PostgreSQL prod)
│   ├── middleware/auth.py         # JWT Auth & RBAC Middleware
│   ├── services/
│   │   ├── compatibility_engine.py # Bộ máy kiểm tra xung khắc sinh học & gợi ý phụ kiện
│   │   └── payment_service.py     # Xử lý đặt hàng & cổng thanh toán VNPay/MoMo Sandbox
│   └── controllers/               # REST API Controllers (Auth, Catalog, Compatibility, Orders)
├── database/
│   ├── schema_postgresql.sql      # DDL chuẩn PostgreSQL (8 bảng)
│   ├── schema_mysql.sql           # DDL chuẩn MySQL (8 bảng)
│   ├── schema_sqlite.sql          # DDL chuẩn SQLite (8 bảng)
│   └── seed.py                    # Dữ liệu mẫu: 56 sản phẩm, 120+ quy tắc, 25 users, 60 orders, 75 reviews
├── frontend/
│   ├── index.html                 # Single Page Application
│   ├── css/styles.css             # Giao diện Responsive Aquatic Theme
│   ├── js/                        # API client, Router, Views (Customer + Admin)
│   └── assets/images/             # Ảnh minh họa SVG cho từng loài cá & phụ kiện
├── tests/
│   └── test_api.py                # Bộ kiểm thử tự động API & nghiệp vụ
├── render.yaml                    # Cấu hình deploy 1-click lên Render
├── Procfile                       # Cấu hình chạy Gunicorn trên Cloud
└── requirements.txt               # Thư viện Python cho môi trường Production
```

## Hướng dẫn chạy Local (Python >= 3.10)

Không cần cài thêm thư viện ngoài để chạy local (chạy thuần bằng Python Standard Library + SQLite):

```bash
cd aquarium-shop
python backend/app.py
```

Sau khi khởi động, truy cập:
- **Website**: `http://127.0.0.1:8000`
- **Health Check**: `http://127.0.0.1:8000/api/health`

### Tài khoản Demo mặc định
- **Quản trị viên (Admin)**: `admin@aquabio.vn` / `Admin@123`
- **Khách hàng mẫu (Customer)**: `nhat.dam@aquabio.vn` / `123456`

## Chạy kiểm thử tự động

```bash
python -m unittest discover -s tests -v
```

## Triển khai lên Cloud (Render / Railway)

1. Đẩy thư mục `aquarium-shop` lên GitHub repository.
2. Trên **Render**, chọn **New -> Blueprint** và trỏ đến file `render.yaml` (hoặc tạo Web Service với Build Command `pip install -r requirements.txt` và Start Command `gunicorn backend.app:application`).
3. Thiết lập biến môi trường:
   - `DATABASE_URL`: Chuỗi kết nối PostgreSQL
   - `JWT_SECRET`: Khóa bí mật ký token JWT
   - `AUTO_SEED`: `true` (lần chạy đầu để nạp dữ liệu mẫu)
