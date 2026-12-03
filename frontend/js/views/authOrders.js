import { apiRequest, escHtml, formatVND, orderStatusBadge, paymentStatusBadge, setToken } from "../api.js";

export async function renderAuth(root, state, showToast) {
  root.innerHTML = `
    <div class="container" style="max-width:940px;">
      <div class="grid grid-2" style="align-items:start;">
        <div class="card">
          <h2 style="margin-bottom:14px;">🔐 Đăng nhập</h2>
          <form id="login-form">
            <div class="form-group">
              <label>Email</label>
              <input id="login-email" class="input" type="email" name="email" required placeholder="email@aquabio.vn" />
            </div>
            <div class="form-group">
              <label>Mật khẩu</label>
              <input id="login-password" class="input" type="password" name="password" required placeholder="••••••" />
            </div>
            <button type="submit" class="btn btn-primary" style="width:100%;">Đăng nhập</button>
          </form>

          <div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border);">
            <div style="font-size:0.84rem;color:var(--text-muted);margin-bottom:8px;">Tài khoản dùng thử nhanh:</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button type="button" id="demo-customer-btn" class="btn btn-sm btn-outline">👤 Khách hàng (Đàm Long Nhật)</button>
              <button type="button" id="demo-admin-btn" class="btn btn-sm btn-accent">🛡️ Quản trị viên (Admin)</button>
            </div>
          </div>
        </div>

        <div class="card">
          <h2 style="margin-bottom:14px;">📝 Đăng ký tài khoản mới</h2>
          <form id="register-form">
            <div class="form-group">
              <label>Họ và tên</label>
              <input class="input" name="full_name" required placeholder="Nguyễn Văn A" />
            </div>
            <div class="form-group">
              <label>Email</label>
              <input class="input" type="email" name="email" required placeholder="nguyenvana@gmail.com" />
            </div>
            <div class="form-group">
              <label>Mật khẩu (tối thiểu 6 ký tự)</label>
              <input class="input" type="password" name="password" required minlength="6" />
            </div>
            <div class="grid grid-2">
              <div class="form-group">
                <label>Số điện thoại</label>
                <input class="input" name="phone" placeholder="09xxxxxxxx" />
              </div>
              <div class="form-group">
                <label>Địa chỉ giao hàng</label>
                <input class="input" name="address" placeholder="TP. Thái Nguyên..." />
              </div>
            </div>
            <button type="submit" class="btn btn-accent" style="width:100%;">Tạo tài khoản Khách hàng</button>
          </form>
        </div>
      </div>
    </div>
  `;

  root.querySelector("#demo-customer-btn").addEventListener("click", () => {
    root.querySelector("#login-email").value = "nhat.dam@aquabio.vn";
    root.querySelector("#login-password").value = "123456";
  });

  root.querySelector("#demo-admin-btn").addEventListener("click", () => {
    root.querySelector("#login-email").value = "admin@aquabio.vn";
    root.querySelector("#login-password").value = "Admin@123";
  });

  root.querySelector("#login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await apiRequest("/api/auth/login", {
        method: "POST",
        body: { email: fd.get("email"), password: fd.get("password") },
      });
      setToken(res.token);
      state.user = res.user;
      showToast(`Chào mừng ${res.user.full_name}!`, "success");
      window.location.hash = res.user.role === "ADMIN" ? "#/admin" : "#/";
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelector("#register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await apiRequest("/api/auth/register", {
        method: "POST",
        body: Object.fromEntries(fd.entries()),
      });
      setToken(res.token);
      state.user = res.user;
      showToast("Đăng ký thành công!", "success");
      window.location.hash = "#/";
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

export async function renderOrdersAndProfile(root, state, showToast) {
  if (!state.user) {
    window.location.hash = "#/auth";
    return;
  }
  root.innerHTML = `<div class="container"><div class="card">Đang tải hồ sơ &amp; lịch sử đơn hàng...</div></div>`;
  const [meRes, ordersRes] = await Promise.all([apiRequest("/api/auth/me"), apiRequest("/api/orders/my")]);
  state.user = meRes.user;

  root.innerHTML = `
    <div class="container">
      <div class="grid grid-2" style="align-items:start;">
        <div class="card">
          <h2 style="margin-bottom:14px;">👤 Hồ sơ cá nhân (${escHtml(state.user.role)})</h2>
          <form id="profile-form">
            <div class="form-group">
              <label>Email</label>
              <input class="input" value="${escHtml(state.user.email)}" disabled />
            </div>
            <div class="form-group">
              <label>Họ và tên</label>
              <input class="input" name="full_name" value="${escHtml(state.user.full_name)}" required />
            </div>
            <div class="form-group">
              <label>Số điện thoại</label>
              <input class="input" name="phone" value="${escHtml(state.user.phone)}" />
            </div>
            <div class="form-group">
              <label>Địa chỉ giao hàng mặc định</label>
              <textarea name="address" rows="2">${escHtml(state.user.address)}</textarea>
            </div>
            <button type="submit" class="btn btn-primary btn-sm">Lưu thông tin</button>
          </form>
        </div>

        <div class="card">
          <h2 style="margin-bottom:14px;">📦 Lịch sử đơn hàng (${ordersRes.orders.length})</h2>
          ${
            !ordersRes.orders.length
              ? `<p style="color:var(--text-muted);">Bạn chưa có đơn hàng nào.</p>`
              : `<div style="display:grid;gap:12px;max-height:600px;overflow-y:auto;">
                   ${ordersRes.orders
                     .map((o) => {
                       const ob = orderStatusBadge(o.order_status);
                       const pb = paymentStatusBadge(o.payment_status);
                       const canRetrySandbox = o.payment_method !== "COD" && o.payment_status !== "PAID" && o.order_status !== "CANCELLED";
                       return `
                         <div style="padding:12px;border-radius:10px;border:1px solid var(--border);background:rgba(6,19,37,0.5);">
                           <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                             <strong>Đơn #${o.id} · ${escHtml(o.payment_method)}</strong>
                             <div style="display:flex;gap:6px;">
                               <span class="pill ${ob.cls}">${ob.text}</span>
                               <span class="pill ${pb.cls}">${pb.text}</span>
                             </div>
                           </div>
                           <div style="font-size:0.8rem;color:var(--text-muted);margin:4px 0;">
                             Ngày đặt: ${escHtml(o.created_at)} · Giao đến: ${escHtml(o.shipping_address)}
                           </div>
                           <ul style="margin:6px 0 8px 18px;font-size:0.85rem;">
                             ${o.items
                               .map((it) => `<li>${escHtml(it.product_name)} × ${it.quantity} (${formatVND(it.unit_price)})</li>`)
                               .join("")}
                           </ul>
                           <div style="display:flex;justify-content:space-between;align-items:center;">
                             <strong style="color:#38bdf8;">Tổng: ${formatVND(o.total_amount)}</strong>
                             ${
                               canRetrySandbox
                                 ? `<button class="btn btn-sm btn-accent" data-nav="#/payment-sandbox?orderId=${o.id}&method=${o.payment_method}&amount=${Math.round(
                                     o.total_amount
                                   )}">Thanh toán ${o.payment_method}</button>`
                                 : ""
                             }
                           </div>
                         </div>
                       `;
                     })
                     .join("")}
                 </div>`
          }
        </div>
      </div>
    </div>
  `;

  root.querySelector("#profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await apiRequest("/api/auth/profile", {
        method: "PUT",
        body: Object.fromEntries(fd.entries()),
      });
      state.user = res.user;
      showToast(res.message, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
