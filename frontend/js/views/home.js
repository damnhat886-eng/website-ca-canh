import { apiRequest, escHtml, formatVND, temperamentBadge } from "../api.js";

export function renderProductCard(p, state, opts = {}) {
  const isFish = p.category_type === "FISH";
  const tempBadge = isFish ? temperamentBadge(p.temperament) : null;
  const inAdvisor = state.advisorIds.includes(Number(p.id));

  return `
    <div class="product-card">
      <img class="product-thumb" src="${escHtml(p.image_url)}" alt="${escHtml(p.name)}" data-nav="#/product/${p.id}" />
      <div class="product-body">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <span class="pill ${isFish ? "pill-info" : "pill-success"}" style="font-size:0.7rem;">${escHtml(p.category_name)}</span>
          ${p.avg_rating > 0 ? `<span style="font-size:0.8rem;color:#fbbf24;">★ ${p.avg_rating}</span>` : ""}
        </div>
        <div class="product-title" data-nav="#/product/${p.id}">${escHtml(p.name)}</div>
        ${
          isFish && p.min_ph != null
            ? `<div class="bio-chips">
                 <span class="bio-chip">pH ${p.min_ph}–${p.max_ph}</span>
                 <span class="bio-chip">${p.min_temp}–${p.max_temp}°C</span>
                 <span class="bio-chip">${p.max_size_cm} cm</span>
                 <span class="pill ${tempBadge.cls}" style="font-size:0.7rem;padding:2px 7px;">${tempBadge.text}</span>
               </div>`
            : `<div class="bio-chips"><span class="bio-chip">Phụ kiện thủy sinh</span><span class="bio-chip">Còn ${p.stock_quantity}</span></div>`
        }
        <div class="price-row">
          <div>
            <div class="price">${formatVND(p.price)}</div>
            <div style="font-size:0.74rem;color:var(--text-muted);">Kho: ${p.stock_quantity}</div>
          </div>
          <div style="display:flex;gap:6px;">
            ${
              isFish && !opts.hideCompare
                ? `<button class="btn btn-sm ${inAdvisor ? "btn-accent" : "btn-outline"}" data-toggle-advisor="${p.id}" title="Thêm vào bộ kiểm tra tương thích">
                     ${inAdvisor ? "✓ Đã chọn" : "⚖️ Ghép bể"}
                   </button>`
                : ""
            }
            <button class="btn btn-sm btn-primary" data-add-cart="${p.id}" ${p.stock_quantity <= 0 ? "disabled" : ""}>
              ${p.stock_quantity > 0 ? "+ Giỏ" : "Hết hàng"}
            </button>
          </div>
        </div>
      </div>
    </div>
  `;
}

export async function renderHome(root, state) {
  root.innerHTML = `<div class="container"><div class="card">Đang tải dữ liệu cửa hàng cá cảnh...</div></div>`;
  const [catRes, fishRes, accRes] = await Promise.all([
    apiRequest("/api/categories"),
    apiRequest("/api/products?type=FISH&sort=rating_desc"),
    apiRequest("/api/products?type=ACCESSORY&sort=id_asc"),
  ]);

  const featuredFish = fishRes.products.slice(0, 8);
  const featuredAcc = accRes.products.slice(0, 4);

  root.innerHTML = `
    <div class="container">
      <section class="hero">
        <div>
          <span class="pill pill-info" style="margin-bottom:12px;">🧬 Tích hợp Bộ máy Kiểm tra Xung khắc Sinh học</span>
          <h1>Chọn Cá Cảnh Chuẩn Môi Trường Nước &amp; An Toàn Cho Bể</h1>
          <p>
            Khám phá hơn 50 loài cá cảnh và phụ kiện thủy sinh. Hệ thống tự động đối chiếu độ pH, nhiệt độ,
            tập tính, ma trận xung khắc loài và gợi ý phụ kiện đi kèm ngay khi bạn chọn mua.
          </p>
          <div style="display:flex;gap:12px;flex-wrap:wrap;">
            <button class="btn btn-primary" data-nav="#/advisor">⚖️ Mở Công cụ Kiểm tra Tương thích</button>
            <button class="btn btn-outline" data-nav="#/catalog">🔍 Khám phá Toàn bộ Sản phẩm</button>
          </div>
        </div>
        <div class="card" style="background:rgba(6,19,37,0.72);">
          <h3 style="margin-bottom:10px;">💧 Tìm cá hợp thông số bể của bạn</h3>
          <p style="font-size:0.84rem;color:var(--text-muted);margin-bottom:14px;">
            Nhập độ pH và nhiệt độ bể hiện tại để lọc chính xác các loài cá có thể sống khỏe mạnh.
          </p>
          <form id="quick-water-form">
            <div class="grid grid-2">
              <div class="form-group">
                <label>Độ pH bể (5.5 – 8.5)</label>
                <input class="input" type="number" step="0.1" min="4" max="9.5" name="ph" value="7.0" />
              </div>
              <div class="form-group">
                <label>Nhiệt độ (°C)</label>
                <input class="input" type="number" step="0.5" min="10" max="35" name="temp" value="25" />
              </div>
            </div>
            <div class="form-group">
              <label>Tập tính mong muốn</label>
              <select name="temperament">
                <option value="">Tất cả tập tính</option>
                <option value="PEACEFUL">Hiền lành (Nuôi cộng đồng)</option>
                <option value="SEMI_AGGRESSIVE">Bán hung dữ</option>
                <option value="AGGRESSIVE">Hung dữ (Cá săn mồi)</option>
              </select>
            </div>
            <button type="submit" class="btn btn-accent" style="width:100%;">Lọc loài cá phù hợp ngay</button>
          </form>
        </div>
      </section>

      <div class="section-header">
        <h2>📂 Danh mục Cá cảnh &amp; Phụ kiện</h2>
        <button class="btn btn-sm btn-outline" data-nav="#/catalog">Xem tất cả →</button>
      </div>
      <div class="grid grid-4">
        ${catRes.categories
          .slice(0, 8)
          .map(
            (c) => `
            <div class="card" style="cursor:pointer;padding:14px;" data-nav="#/catalog?category_id=${c.id}">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span class="pill ${c.type === "FISH" ? "pill-info" : "pill-success"}">${c.type === "FISH" ? "🐠 Cá cảnh" : "🛠️ Phụ kiện"}</span>
                <span style="color:var(--text-muted);font-size:0.82rem;">${c.product_count} SP</span>
              </div>
              <div style="font-weight:700;margin-top:8px;">${escHtml(c.name)}</div>
            </div>
          `
          )
          .join("")}
      </div>

      <div class="section-header">
        <h2>🐠 Cá cảnh nổi bật (Kèm thông số sinh học)</h2>
        <button class="btn btn-sm btn-outline" data-nav="#/catalog?type=FISH">Xem tất cả cá (${fishRes.total}) →</button>
      </div>
      <div class="grid grid-4">
        ${featuredFish.map((p) => renderProductCard(p, state)).join("")}
      </div>

      <div class="section-header">
        <h2>🛠️ Phụ kiện Thủy sinh thiết yếu</h2>
        <button class="btn btn-sm btn-outline" data-nav="#/catalog?type=ACCESSORY">Xem tất cả phụ kiện (${accRes.total}) →</button>
      </div>
      <div class="grid grid-4">
        ${featuredAcc.map((p) => renderProductCard(p, state)).join("")}
      </div>
    </div>
  `;

  root.querySelector("#quick-water-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const params = new URLSearchParams({ type: "FISH" });
    if (fd.get("ph")) params.set("ph", fd.get("ph"));
    if (fd.get("temp")) params.set("temp", fd.get("temp"));
    if (fd.get("temperament")) params.set("temperament", fd.get("temperament"));
    window.location.hash = `#/catalog?${params.toString()}`;
  });
}
