import {
  apiRequest,
  compatStatusBadge,
  escHtml,
  formatVND,
  orderStatusBadge,
  paymentStatusBadge,
  temperamentBadge,
} from "../api.js";

export async function renderAdmin(root, state, showToast) {
  if (!state.user || state.user.role !== "ADMIN") {
    root.innerHTML = `
      <div class="container">
        <div class="alert alert-danger">
          Bạn cần đăng nhập bằng tài khoản Quản trị viên (<code>admin@aquabio.vn</code> / <code>Admin@123</code>) để truy cập phân hệ Quản trị.
        </div>
        <button class="btn btn-primary" data-nav="#/auth">Đi tới trang Đăng nhập</button>
      </div>
    `;
    return;
  }

  let activeTab = state.adminTab || "stats";

  root.innerHTML = `
    <div class="container">
      <div class="section-header" style="margin-top:0;">
        <div>
          <h2>🛡️ Phân hệ Quản trị Hệ thống &amp; Ma trận Tương thích</h2>
          <p style="color:var(--text-muted);font-size:0.9rem;">Quản lý doanh thu, tồn kho cá sống, đơn hàng, sản phẩm, thông số sinh học và ma trận xung khắc loài.</p>
        </div>
      </div>

      <div class="tabs">
        <button class="tab-btn ${activeTab === "stats" ? "active" : ""}" data-admin-tab="stats">📊 Doanh thu &amp; Tồn kho</button>
        <button class="tab-btn ${activeTab === "orders" ? "active" : ""}" data-admin-tab="orders">📦 Quản lý Đơn hàng</button>
        <button class="tab-btn ${activeTab === "products" ? "active" : ""}" data-admin-tab="products">🐠 Danh mục &amp; Sản phẩm</button>
        <button class="tab-btn ${activeTab === "matrix" ? "active" : ""}" data-admin-tab="matrix">🧬 Thông số Sinh học &amp; Ma trận Cá</button>
      </div>

      <div id="admin-tab-body"></div>
    </div>
  `;

  root.querySelectorAll("[data-admin-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.adminTab = btn.dataset.adminTab;
      renderAdmin(root, state, showToast);
    });
  });

  const body = root.querySelector("#admin-tab-body");
  if (activeTab === "stats") await renderStatsTab(body);
  else if (activeTab === "orders") await renderOrdersTab(body, showToast);
  else if (activeTab === "products") await renderProductsTab(body, showToast);
  else if (activeTab === "matrix") await renderMatrixTab(body, showToast);
}

async function renderStatsTab(container) {
  container.innerHTML = `<div class="card">Đang tải thống kê...</div>`;
  const data = await apiRequest("/api/admin/stats");
  const s = data.summary;
  const c = data.counts;
  const maxRev = Math.max(1, ...data.monthly_revenue.map((m) => Number(m.revenue)));

  container.innerHTML = `
    <div class="grid grid-4" style="margin-bottom:20px;">
      <div class="stat-card">
        <div class="stat-label">Tổng doanh thu (Đơn hợp lệ)</div>
        <div class="stat-value" style="color:#38bdf8;">${formatVND(s.total_revenue)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Doanh thu đã thanh toán</div>
        <div class="stat-value" style="color:#4ade80;">${formatVND(s.paid_revenue)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Đơn hàng (Chờ duyệt: ${s.pending_orders})</div>
        <div class="stat-value">${s.total_orders}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Tồn kho cá sống (${c.total_fish_species} loài)</div>
        <div class="stat-value" style="color:#2dd4bf;">${c.total_live_fish_stock} con</div>
      </div>
    </div>

    <div class="grid grid-2" style="margin-bottom:20px;">
      <div class="card">
        <h3 style="margin-bottom:14px;">📈 Doanh thu theo tháng</h3>
        <div style="display:grid;gap:10px;">
          ${data.monthly_revenue
            .map((m) => {
              const pct = Math.round((Number(m.revenue) / maxRev) * 100);
              return `
                <div>
                  <div style="display:flex;justify-content:space-between;font-size:0.85rem;margin-bottom:4px;">
                    <span>${escHtml(m.month)} (${m.order_count} đơn)</span>
                    <strong>${formatVND(m.revenue)}</strong>
                  </div>
                  <div style="height:10px;background:rgba(255,255,255,0.08);border-radius:999px;overflow:hidden;">
                    <div style="width:${pct}%;height:100%;background:linear-gradient(90deg,var(--primary),var(--accent));"></div>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>
      </div>

      <div class="card">
        <h3 style="margin-bottom:14px;">⚠️ Cảnh báo cá sống sắp hết tồn kho (&le; 15 con)</h3>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Loài cá</th><th>Danh mục</th><th>Tồn kho</th></tr></thead>
            <tbody>
              ${data.low_stock_fish
                .map(
                  (f) => `
                  <tr>
                    <td>${escHtml(f.name)}</td>
                    <td>${escHtml(f.category_name)}</td>
                    <td><span class="pill ${f.stock_quantity <= 10 ? "pill-danger" : "pill-warning"}">${f.stock_quantity} con</span></td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="card">
      <h3 style="margin-bottom:12px;">🏆 Top sản phẩm bán chạy</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Sản phẩm</th><th>Loại</th><th>Số lượng đã bán</th><th>Doanh thu</th></tr></thead>
          <tbody>
            ${data.top_products
              .map(
                (tp) => `
                <tr>
                  <td><strong>${escHtml(tp.name)}</strong></td>
                  <td><span class="pill ${tp.category_type === "FISH" ? "pill-info" : "pill-success"}">${tp.category_type}</span></td>
                  <td>${tp.units_sold}</td>
                  <td><strong>${formatVND(tp.revenue)}</strong></td>
                </tr>
              `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function renderOrdersTab(container, showToast) {
  container.innerHTML = `<div class="card">Đang tải danh sách đơn hàng...</div>`;
  const res = await apiRequest("/api/admin/orders");

  container.innerHTML = `
    <div class="card">
      <h3 style="margin-bottom:14px;">Danh sách toàn bộ đơn hàng (${res.orders.length})</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mã</th>
              <th>Khách hàng</th>
              <th>Mặt hàng</th>
              <th>Tổng tiền</th>
              <th>Thanh toán</th>
              <th>Trạng thái đơn</th>
              <th>Thao tác duyệt</th>
            </tr>
          </thead>
          <tbody>
            ${res.orders
              .map((o) => {
                const ob = orderStatusBadge(o.order_status);
                const pb = paymentStatusBadge(o.payment_status);
                return `
                  <tr>
                    <td><strong>#${o.id}</strong></td>
                    <td>
                      <div>${escHtml(o.customer_name)}</div>
                      <small style="color:var(--text-muted);">${escHtml(o.customer_phone || "")}</small>
                    </td>
                    <td style="font-size:0.8rem;">
                      ${o.items.map((it) => `${escHtml(it.product_name)} ×${it.quantity}`).join("<br>")}
                    </td>
                    <td><strong>${formatVND(o.total_amount)}</strong></td>
                    <td>
                      <div>${escHtml(o.payment_method)}</div>
                      <span class="pill ${pb.cls}" style="font-size:0.7rem;">${pb.text}</span>
                    </td>
                    <td><span class="pill ${ob.cls}">${ob.text}</span></td>
                    <td>
                      <div style="display:flex;gap:6px;align-items:center;">
                        <select class="input" style="padding:5px 8px;font-size:0.8rem;min-width:130px;" data-order-sel="${o.id}">
                          ${["PENDING", "CONFIRMED", "SHIPPING", "COMPLETED", "CANCELLED"]
                            .map((st) => `<option value="${st}" ${o.order_status === st ? "selected" : ""}>${st}</option>`)
                            .join("")}
                        </select>
                        <button class="btn btn-sm btn-primary" data-save-order="${o.id}">Lưu</button>
                      </div>
                    </td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-save-order]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const oid = Number(btn.dataset.saveOrder);
      const sel = container.querySelector(`[data-order-sel="${oid}"]`);
      try {
        const out = await apiRequest(`/api/admin/orders/${oid}/status`, {
          method: "PATCH",
          body: { order_status: sel.value },
        });
        showToast(out.message, "success");
        await renderOrdersTab(container, showToast);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

async function renderProductsTab(container, showToast) {
  container.innerHTML = `<div class="card">Đang tải danh mục &amp; sản phẩm...</div>`;
  const [catRes, prodRes] = await Promise.all([apiRequest("/api/categories"), apiRequest("/api/products")]);

  container.innerHTML = `
    <div class="grid grid-2" style="align-items:start;margin-bottom:20px;">
      <div class="card">
        <h3 style="margin-bottom:12px;">➕ Thêm Sản phẩm mới (Cá cảnh / Phụ kiện)</h3>
        <form id="admin-add-product-form">
          <div class="grid grid-2">
            <div class="form-group">
              <label>Tên sản phẩm</label>
              <input class="input" name="name" required placeholder="VD: Cá Neon Đen" />
            </div>
            <div class="form-group">
              <label>Danh mục</label>
              <select name="category_id" id="new-prod-cat">
                ${catRes.categories
                  .map((c) => `<option value="${c.id}" data-type="${c.type}">${escHtml(c.name)} (${c.type})</option>`)
                  .join("")}
              </select>
            </div>
          </div>
          <div class="grid grid-2">
            <div class="form-group">
              <label>Giá bán (VNĐ)</label>
              <input class="input" type="number" name="price" required min="0" value="35000" />
            </div>
            <div class="form-group">
              <label>Số lượng tồn kho</label>
              <input class="input" type="number" name="stock_quantity" required min="0" value="40" />
            </div>
          </div>
          <div class="form-group">
            <label>Mô tả</label>
            <textarea name="description" rows="2" placeholder="Mô tả đặc điểm sản phẩm..."></textarea>
          </div>
          <div id="new-fish-bio-fields" style="padding:12px;border-radius:10px;background:rgba(6,19,37,0.6);margin-bottom:12px;">
            <div style="font-weight:700;font-size:0.86rem;margin-bottom:8px;">🧬 Thông số sinh học (cho Cá cảnh)</div>
            <div class="grid grid-2">
              <div class="form-group"><label>Tên khoa học</label><input class="input" name="scientific_name" value="Hyphessobrycon herbertaxelrodi" /></div>
              <div class="form-group">
                <label>Tập tính</label>
                <select name="temperament">
                  <option value="PEACEFUL">Hiền lành (PEACEFUL)</option>
                  <option value="SEMI_AGGRESSIVE">Bán hung dữ</option>
                  <option value="AGGRESSIVE">Hung dữ</option>
                </select>
              </div>
            </div>
            <div class="grid grid-4">
              <div class="form-group"><label>pH Min</label><input class="input" type="number" step="0.1" name="min_ph" value="6.0" /></div>
              <div class="form-group"><label>pH Max</label><input class="input" type="number" step="0.1" name="max_ph" value="7.4" /></div>
              <div class="form-group"><label>Temp Min</label><input class="input" type="number" step="0.5" name="min_temp" value="22" /></div>
              <div class="form-group"><label>Temp Max</label><input class="input" type="number" step="0.5" name="max_temp" value="27" /></div>
            </div>
            <div class="form-group"><label>Kích thước tối đa (cm)</label><input class="input" type="number" name="max_size_cm" value="4" /></div>
          </div>
          <button type="submit" class="btn btn-primary btn-sm">Tạo sản phẩm</button>
        </form>
      </div>

      <div class="card">
        <h3 style="margin-bottom:12px;">📂 Quản lý Danh mục (${catRes.categories.length})</h3>
        <form id="admin-add-cat-form" style="display:flex;gap:8px;margin-bottom:14px;">
          <input class="input" name="name" placeholder="Tên danh mục mới..." required />
          <select name="type" style="width:140px;">
            <option value="FISH">FISH</option>
            <option value="ACCESSORY">ACCESSORY</option>
          </select>
          <button type="submit" class="btn btn-accent btn-sm">Thêm</button>
        </form>
        <div class="table-wrap" style="max-height:360px;overflow-y:auto;">
          <table>
            <thead><tr><th>ID</th><th>Tên danh mục</th><th>Loại</th><th>SL SP</th><th></th></tr></thead>
            <tbody>
              ${catRes.categories
                .map(
                  (c) => `
                  <tr>
                    <td>${c.id}</td>
                    <td>${escHtml(c.name)}</td>
                    <td><span class="pill ${c.type === "FISH" ? "pill-info" : "pill-success"}">${c.type}</span></td>
                    <td>${c.product_count}</td>
                    <td><button class="btn btn-sm btn-danger" data-del-cat="${c.id}">Xóa</button></td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="card">
      <h3 style="margin-bottom:12px;">Danh sách Sản phẩm (${prodRes.total})</h3>
      <div class="table-wrap" style="max-height:480px;overflow-y:auto;">
        <table>
          <thead><tr><th>ID</th><th>Sản phẩm</th><th>Danh mục</th><th>Giá</th><th>Tồn kho</th><th>Thao tác nhanh</th></tr></thead>
          <tbody>
            ${prodRes.products
              .map(
                (p) => `
                <tr>
                  <td>#${p.id}</td>
                  <td><strong>${escHtml(p.name)}</strong></td>
                  <td>${escHtml(p.category_name)}</td>
                  <td><input class="input" type="number" style="width:110px;padding:4px 8px;" value="${p.price}" data-p-price="${p.id}" /></td>
                  <td><input class="input" type="number" style="width:80px;padding:4px 8px;" value="${p.stock_quantity}" data-p-stock="${p.id}" /></td>
                  <td style="display:flex;gap:6px;">
                    <button class="btn btn-sm btn-primary" data-save-prod="${p.id}">Cập nhật</button>
                    <button class="btn btn-sm btn-danger" data-del-prod="${p.id}">Xóa</button>
                  </td>
                </tr>
              `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  const catSelect = container.querySelector("#new-prod-cat");
  const bioBox = container.querySelector("#new-fish-bio-fields");
  function syncBioVisibility() {
    const opt = catSelect.options[catSelect.selectedIndex];
    bioBox.style.display = opt?.dataset.type === "FISH" ? "block" : "none";
  }
  catSelect.addEventListener("change", syncBioVisibility);
  syncBioVisibility();

  container.querySelector("#admin-add-product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const opt = catSelect.options[catSelect.selectedIndex];
    const isFish = opt?.dataset.type === "FISH";
    const payload = {
      name: fd.get("name"),
      category_id: Number(fd.get("category_id")),
      price: Number(fd.get("price")),
      stock_quantity: Number(fd.get("stock_quantity")),
      description: fd.get("description"),
      biological_profile: isFish
        ? {
            scientific_name: fd.get("scientific_name"),
            temperament: fd.get("temperament"),
            min_ph: Number(fd.get("min_ph")),
            max_ph: Number(fd.get("max_ph")),
            min_temp: Number(fd.get("min_temp")),
            max_temp: Number(fd.get("max_temp")),
            max_size_cm: Number(fd.get("max_size_cm")),
          }
        : null,
    };
    try {
      await apiRequest("/api/products", { method: "POST", body: payload });
      showToast("Đã thêm sản phẩm mới!", "success");
      await renderProductsTab(container, showToast);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelector("#admin-add-cat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await apiRequest("/api/categories", { method: "POST", body: Object.fromEntries(fd.entries()) });
      showToast("Đã thêm danh mục!", "success");
      await renderProductsTab(container, showToast);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelectorAll("[data-del-cat]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiRequest(`/api/categories/${btn.dataset.delCat}`, { method: "DELETE" });
        showToast("Đã xóa danh mục", "success");
        await renderProductsTab(container, showToast);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  container.querySelectorAll("[data-save-prod]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pid = Number(btn.dataset.saveProd);
      const price = Number(container.querySelector(`[data-p-price="${pid}"]`).value);
      const stock = Number(container.querySelector(`[data-p-stock="${pid}"]`).value);
      try {
        await apiRequest(`/api/products/${pid}`, { method: "PUT", body: { price, stock_quantity: stock } });
        showToast(`Đã cập nhật sản phẩm #${pid}`, "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  container.querySelectorAll("[data-del-prod]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiRequest(`/api/products/${btn.dataset.delProd}`, { method: "DELETE" });
        showToast("Đã xóa sản phẩm", "success");
        await renderProductsTab(container, showToast);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

async function renderMatrixTab(container, showToast) {
  container.innerHTML = `<div class="card">Đang tải thông số sinh học &amp; ma trận quy tắc...</div>`;
  const [fishRes, rulesRes] = await Promise.all([
    apiRequest("/api/products?type=FISH"),
    apiRequest("/api/compatibility/rules"),
  ]);
  const fishes = fishRes.products;

  container.innerHTML = `
    <div class="grid grid-2" style="align-items:start;margin-bottom:20px;">
      <div class="card">
        <h3 style="margin-bottom:12px;">⚖️ Thiết lập / Cập nhật Quy tắc Tương thích</h3>
        <form id="rule-upsert-form">
          <div class="grid grid-2">
            <div class="form-group">
              <label>Loài cá A</label>
              <select name="species_a_id">
                ${fishes.map((f) => `<option value="${f.id}">${escHtml(f.name)}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Loài cá B</label>
              <select name="species_b_id">
                ${fishes.map((f, idx) => `<option value="${f.id}" ${idx === 1 ? "selected" : ""}>${escHtml(f.name)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="form-group">
            <label>Mức độ tương thích</label>
            <select name="status">
              <option value="COMPATIBLE">COMPATIBLE — Tương thích tốt</option>
              <option value="WARNING">WARNING — Cảnh báo cần lưu ý</option>
              <option value="INCOMPATIBLE">INCOMPATIBLE — Xung khắc nghiêm trọng</option>
            </select>
          </div>
          <div class="form-group">
            <label>Lý do sinh học / Giải thích</label>
            <textarea name="reason" rows="2" required placeholder="VD: Chênh lệch dải nhiệt độ hoặc cá lớn dễ rỉa vây..."></textarea>
          </div>
          <button type="submit" class="btn btn-primary btn-sm">Lưu quy tắc vào Ma trận</button>
        </form>
      </div>

      <div class="card">
        <h3 style="margin-bottom:12px;">🧬 Cập nhật nhanh Thông số Sinh học Loài cá</h3>
        <form id="bio-update-form">
          <div class="form-group">
            <label>Chọn loài cá cần cập nhật</label>
            <select id="bio-fish-select" name="product_id">
              ${fishes.map((f) => `<option value="${f.id}">${escHtml(f.name)}</option>`).join("")}
            </select>
          </div>
          <div class="grid grid-2">
            <div class="form-group"><label>Tên khoa học</label><input class="input" id="bio-sci" name="scientific_name" required /></div>
            <div class="form-group">
              <label>Tập tính</label>
              <select id="bio-temp-type" name="temperament">
                <option value="PEACEFUL">PEACEFUL</option>
                <option value="SEMI_AGGRESSIVE">SEMI_AGGRESSIVE</option>
                <option value="AGGRESSIVE">AGGRESSIVE</option>
              </select>
            </div>
          </div>
          <div class="grid grid-4">
            <div class="form-group"><label>pH Min</label><input class="input" id="bio-min-ph" type="number" step="0.1" name="min_ph" required /></div>
            <div class="form-group"><label>pH Max</label><input class="input" id="bio-max-ph" type="number" step="0.1" name="max_ph" required /></div>
            <div class="form-group"><label>Temp Min</label><input class="input" id="bio-min-t" type="number" step="0.5" name="min_temp" required /></div>
            <div class="form-group"><label>Temp Max</label><input class="input" id="bio-max-t" type="number" step="0.5" name="max_temp" required /></div>
          </div>
          <div class="form-group"><label>Kích thước tối đa (cm)</label><input class="input" id="bio-size" type="number" name="max_size_cm" required /></div>
          <button type="submit" class="btn btn-accent btn-sm">Cập nhật thông số sinh học</button>
        </form>
      </div>
    </div>

    <div class="card">
      <h3 style="margin-bottom:12px;">📋 Danh sách Ma trận Quy tắc Tương thích (${rulesRes.total} quy tắc)</h3>
      <div class="table-wrap" style="max-height:480px;overflow-y:auto;">
        <table>
          <thead><tr><th>ID</th><th>Loài A</th><th>Loài B</th><th>Trạng thái</th><th>Lý do</th><th></th></tr></thead>
          <tbody>
            ${rulesRes.rules
              .map((r) => {
                const b = compatStatusBadge(r.status);
                return `
                  <tr>
                    <td>#${r.id}</td>
                    <td>${escHtml(r.species_a_name)}</td>
                    <td>${escHtml(r.species_b_name)}</td>
                    <td><span class="pill ${b.cls}">${b.text}</span></td>
                    <td style="font-size:0.82rem;color:var(--text-muted);">${escHtml(r.reason)}</td>
                    <td><button class="btn btn-sm btn-danger" data-del-rule="${r.id}">Xóa</button></td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  const bioSel = container.querySelector("#bio-fish-select");
  function populateBioForm() {
    const f = fishes.find((x) => Number(x.id) === Number(bioSel.value));
    if (!f) return;
    container.querySelector("#bio-sci").value = f.scientific_name || "";
    container.querySelector("#bio-temp-type").value = f.temperament || "PEACEFUL";
    container.querySelector("#bio-min-ph").value = f.min_ph ?? 6.5;
    container.querySelector("#bio-max-ph").value = f.max_ph ?? 7.5;
    container.querySelector("#bio-min-t").value = f.min_temp ?? 22;
    container.querySelector("#bio-max-t").value = f.max_temp ?? 28;
    container.querySelector("#bio-size").value = f.max_size_cm ?? 6;
  }
  bioSel.addEventListener("change", populateBioForm);
  populateBioForm();

  container.querySelector("#rule-upsert-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const out = await apiRequest("/api/compatibility/rules", {
        method: "POST",
        body: {
          species_a_id: Number(fd.get("species_a_id")),
          species_b_id: Number(fd.get("species_b_id")),
          status: fd.get("status"),
          reason: fd.get("reason"),
        },
      });
      showToast(out.message, "success");
      await renderMatrixTab(container, showToast);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelector("#bio-update-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const pid = Number(fd.get("product_id"));
    try {
      const out = await apiRequest(`/api/admin/biological-profiles/${pid}`, {
        method: "PUT",
        body: {
          scientific_name: fd.get("scientific_name"),
          temperament: fd.get("temperament"),
          min_ph: Number(fd.get("min_ph")),
          max_ph: Number(fd.get("max_ph")),
          min_temp: Number(fd.get("min_temp")),
          max_temp: Number(fd.get("max_temp")),
          max_size_cm: Number(fd.get("max_size_cm")),
        },
      });
      showToast(out.message, "success");
      await renderMatrixTab(container, showToast);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  container.querySelectorAll("[data-del-rule]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiRequest(`/api/compatibility/rules/${btn.dataset.delRule}`, { method: "DELETE" });
        showToast("Đã xóa quy tắc", "success");
        await renderMatrixTab(container, showToast);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}
