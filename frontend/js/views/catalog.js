import { apiRequest, escHtml } from "../api.js";
import { renderProductCard } from "./home.js";

export async function renderCatalog(root, state, queryStr) {
  const params = new URLSearchParams(queryStr || "");
  const initial = {
    q: params.get("q") || "",
    type: params.get("type") || "",
    category_id: params.get("category_id") || "",
    ph: params.get("ph") || "",
    temp: params.get("temp") || "",
    temperament: params.get("temperament") || "",
    max_size: params.get("max_size") || "",
    sort: params.get("sort") || "id_asc",
  };

  root.innerHTML = `<div class="container"><div class="card">Đang tải danh mục sản phẩm...</div></div>`;
  const catRes = await apiRequest("/api/categories");

  root.innerHTML = `
    <div class="container">
      <div class="section-header" style="margin-top:0;">
        <div>
          <h2>🔍 Tìm kiếm &amp; Lọc theo Thông số Nước</h2>
          <p style="color:var(--text-muted);font-size:0.9rem;">Lọc chính xác loài cá theo độ pH, nhiệt độ (°C), tập tính, kích thước hoặc phụ kiện thủy sinh.</p>
        </div>
        <button class="btn btn-accent" data-nav="#/advisor">⚖️ Kiểm tra tương thích (${state.advisorIds.length} loài đã chọn)</button>
      </div>

      <form id="catalog-filter-form" class="card" style="margin-bottom:22px;">
        <div class="grid grid-4">
          <div class="form-group">
            <label>Từ khóa (tên Việt / tên khoa học)</label>
            <input class="input" name="q" value="${escHtml(initial.q)}" placeholder="Ví dụ: Neon, Betta, Sưởi..." />
          </div>
          <div class="form-group">
            <label>Phân loại</label>
            <select name="type">
              <option value="">Tất cả (Cá &amp; Phụ kiện)</option>
              <option value="FISH" ${initial.type === "FISH" ? "selected" : ""}>Chỉ Cá cảnh</option>
              <option value="ACCESSORY" ${initial.type === "ACCESSORY" ? "selected" : ""}>Chỉ Phụ kiện thủy sinh</option>
            </select>
          </div>
          <div class="form-group">
            <label>Danh mục chi tiết</label>
            <select name="category_id">
              <option value="">Tất cả danh mục</option>
              ${catRes.categories
                .map(
                  (c) =>
                    `<option value="${c.id}" ${String(c.id) === initial.category_id ? "selected" : ""}>${escHtml(c.name)} (${c.product_count})</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Sắp xếp</label>
            <select name="sort">
              <option value="id_asc" ${initial.sort === "id_asc" ? "selected" : ""}>Mặc định</option>
              <option value="price_asc" ${initial.sort === "price_asc" ? "selected" : ""}>Giá tăng dần</option>
              <option value="price_desc" ${initial.sort === "price_desc" ? "selected" : ""}>Giá giảm dần</option>
              <option value="rating_desc" ${initial.sort === "rating_desc" ? "selected" : ""}>Đánh giá cao nhất</option>
            </select>
          </div>
        </div>

        <div class="grid grid-4">
          <div class="form-group">
            <label>Độ pH bể (VD: 6.8)</label>
            <input class="input" type="number" step="0.1" min="4" max="9.5" name="ph" value="${escHtml(initial.ph)}" placeholder="Để trống nếu không lọc" />
          </div>
          <div class="form-group">
            <label>Nhiệt độ bể (°C, VD: 25)</label>
            <input class="input" type="number" step="0.5" min="10" max="35" name="temp" value="${escHtml(initial.temp)}" placeholder="Để trống nếu không lọc" />
          </div>
          <div class="form-group">
            <label>Tập tính loài cá</label>
            <select name="temperament">
              <option value="">Mọi tập tính</option>
              <option value="PEACEFUL" ${initial.temperament === "PEACEFUL" ? "selected" : ""}>Hiền lành</option>
              <option value="SEMI_AGGRESSIVE" ${initial.temperament === "SEMI_AGGRESSIVE" ? "selected" : ""}>Bán hung dữ</option>
              <option value="AGGRESSIVE" ${initial.temperament === "AGGRESSIVE" ? "selected" : ""}>Hung dữ</option>
            </select>
          </div>
          <div class="form-group">
            <label>Kích thước tối đa (cm &lt;=)</label>
            <input class="input" type="number" min="1" max="100" name="max_size" value="${escHtml(initial.max_size)}" placeholder="VD: 10 cm" />
          </div>
        </div>

        <div style="display:flex;gap:10px;justify-content:flex-end;">
          <button type="button" id="reset-filter-btn" class="btn btn-outline btn-sm">Đặt lại bộ lọc</button>
          <button type="submit" class="btn btn-primary btn-sm">Áp dụng bộ lọc</button>
        </div>
      </form>

      <div id="catalog-results-meta" style="margin-bottom:12px;color:var(--text-muted);font-size:0.9rem;"></div>
      <div id="catalog-grid" class="grid grid-4"></div>
    </div>
  `;

  async function loadProducts(filterObj) {
    const qs = new URLSearchParams();
    Object.entries(filterObj).forEach(([k, v]) => {
      if (v !== "" && v != null) qs.set(k, v);
    });
    const res = await apiRequest(`/api/products?${qs.toString()}`);
    const meta = root.querySelector("#catalog-results-meta");
    const grid = root.querySelector("#catalog-grid");
    meta.textContent = `Tìm thấy ${res.total} sản phẩm phù hợp.`;
    if (!res.products.length) {
      grid.innerHTML = `<div class="card" style="grid-column:1/-1;text-align:center;">Không có sản phẩm nào khớp điều kiện lọc. Hãy thử mở rộng khoảng pH hoặc nhiệt độ.</div>`;
      return;
    }
    grid.innerHTML = res.products.map((p) => renderProductCard(p, state)).join("");
  }

  const form = root.querySelector("#catalog-filter-form");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const next = Object.fromEntries(fd.entries());
    const qs = new URLSearchParams();
    Object.entries(next).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    window.history.replaceState(null, "", `#/catalog?${qs.toString()}`);
    loadProducts(next);
  });

  root.querySelector("#reset-filter-btn").addEventListener("click", () => {
    window.location.hash = "#/catalog";
  });

  await loadProducts(initial);
}
