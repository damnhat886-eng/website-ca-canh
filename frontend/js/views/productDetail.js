import { apiRequest, compatStatusBadge, escHtml, formatVND, temperamentBadge } from "../api.js";
import { renderProductCard } from "./home.js";

export async function renderProductDetail(root, state, productId, showToast) {
  root.innerHTML = `<div class="container"><div class="card">Đang tải thông tin sản phẩm...</div></div>`;
  const data = await apiRequest(`/api/products/${productId}`);
  const p = data.product;
  const isFish = p.category_type === "FISH";
  const tempBadge = isFish ? temperamentBadge(p.temperament) : null;

  root.innerHTML = `
    <div class="container">
      <div style="margin-bottom:14px;">
        <button class="btn btn-sm btn-outline" data-nav="#/catalog">← Quay lại danh sách</button>
      </div>

      <div class="card grid grid-2" style="gap:24px;align-items:start;">
        <div>
          <img src="${escHtml(p.image_url)}" alt="${escHtml(p.name)}" style="width:100%;border-radius:14px;border:1px solid var(--border);" />
        </div>
        <div>
          <span class="pill ${isFish ? "pill-info" : "pill-success"}">${escHtml(p.category_name)}</span>
          <h1 style="font-size:1.75rem;margin:10px 0 6px;">${escHtml(p.name)}</h1>
          ${p.scientific_name ? `<div style="font-style:italic;color:var(--text-muted);margin-bottom:10px;">Tên khoa học: ${escHtml(p.scientific_name)}</div>` : ""}

          <div style="display:flex;align-items:center;gap:16px;margin:12px 0;">
            <span style="font-size:1.7rem;font-weight:800;color:#38bdf8;">${formatVND(p.price)}</span>
            <span class="pill ${p.stock_quantity > 0 ? "pill-success" : "pill-danger"}">
              ${p.stock_quantity > 0 ? `Còn ${p.stock_quantity} trong kho` : "Tạm hết hàng"}
            </span>
            <span style="color:#fbbf24;font-weight:700;">★ ${data.avg_rating || "Chưa có"} (${data.review_count} đánh giá)</span>
          </div>

          <p style="color:var(--text-muted);margin-bottom:18px;">${escHtml(p.description || "")}</p>

          ${
            isFish && p.min_ph != null
              ? `<div class="card" style="background:rgba(6,19,37,0.7);margin-bottom:18px;padding:14px;">
                   <h3 style="font-size:1rem;margin-bottom:10px;">🧬 Hồ sơ Sinh học (Thông số nuôi chuẩn)</h3>
                   <div class="grid grid-2" style="gap:10px;font-size:0.9rem;">
                     <div>💧 <strong>Độ pH lý tưởng:</strong> ${p.min_ph} – ${p.max_ph}</div>
                     <div>🌡️ <strong>Nhiệt độ:</strong> ${p.min_temp} – ${p.max_temp}°C</div>
                     <div>📏 <strong>Kích thước tối đa:</strong> ${p.max_size_cm} cm</div>
                     <div>🎭 <strong>Tập tính:</strong> <span class="pill ${tempBadge.cls}">${tempBadge.text}</span></div>
                   </div>
                 </div>`
              : ""
          }

          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
            <input id="detail-qty" type="number" class="input" value="1" min="1" max="${Math.max(1, p.stock_quantity)}" style="width:90px;" />
            <button id="detail-add-cart" class="btn btn-primary" ${p.stock_quantity <= 0 ? "disabled" : ""}>🛒 Thêm vào giỏ hàng</button>
            ${
              isFish
                ? `<button class="btn btn-accent" data-toggle-advisor="${p.id}">⚖️ Thêm vào Bộ kiểm tra tương thích</button>`
                : ""
            }
          </div>
        </div>
      </div>

      ${
        isFish && data.compatibility_peers.length
          ? `<div class="section-header"><h2>⚖️ Tương thích nhanh với các loài cá khác</h2></div>
             <div class="grid grid-2">
               ${data.compatibility_peers
                 .map((rule) => {
                   const b = compatStatusBadge(rule.status);
                   return `
                     <div class="card" style="padding:14px;display:flex;gap:12px;align-items:center;">
                       <img src="${escHtml(rule.peer_image_url)}" style="width:76px;height:52px;border-radius:8px;object-fit:cover;" />
                       <div style="flex:1;">
                         <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                           <strong style="cursor:pointer;" data-nav="#/product/${rule.peer_id}">${escHtml(rule.peer_name)}</strong>
                           <span class="pill ${b.cls}">${b.text}</span>
                         </div>
                         <div style="font-size:0.83rem;color:var(--text-muted);margin-top:4px;">${escHtml(rule.reason)}</div>
                       </div>
                     </div>
                   `;
                 })
                 .join("")}
             </div>`
          : ""
      }

      ${
        isFish && data.recommended_accessories.length
          ? `<div class="section-header"><h2>🛠️ Gợi ý phụ kiện thủy sinh đi kèm</h2></div>
             <div class="grid grid-4">
               ${data.recommended_accessories.map((acc) => renderProductCard(acc, state, { hideCompare: true })).join("")}
             </div>`
          : ""
      }

      <div class="section-header"><h2>💬 Đánh giá từ khách hàng (${data.review_count})</h2></div>
      <div class="grid grid-2">
        <div class="card">
          <h3 style="margin-bottom:12px;">Viết đánh giá sản phẩm</h3>
          ${
            state.user
              ? `<form id="review-form">
                   <div class="form-group">
                     <label>Số sao</label>
                     <select name="rating">
                       <option value="5">5 sao — Tuyệt vời</option>
                       <option value="4">4 sao — Rất tốt</option>
                       <option value="3">3 sao — Bình thường</option>
                       <option value="2">2 sao — Cần cải thiện</option>
                       <option value="1">1 sao — Chưa hài lòng</option>
                     </select>
                   </div>
                   <div class="form-group">
                     <label>Nhận xét</label>
                     <textarea name="comment" rows="3" placeholder="Chia sẻ trải nghiệm nuôi cá hoặc chất lượng phụ kiện..."></textarea>
                   </div>
                   <button type="submit" class="btn btn-primary btn-sm">Gửi đánh giá</button>
                 </form>`
              : `<p style="color:var(--text-muted);margin-bottom:10px;">Đăng nhập để gửi đánh giá cho sản phẩm này.</p>
                 <button class="btn btn-outline btn-sm" data-nav="#/auth">Đăng nhập ngay</button>`
          }
        </div>
        <div class="card" style="max-height:360px;overflow-y:auto;">
          ${
            data.reviews.length
              ? data.reviews
                  .map(
                    (r) => `
                    <div style="padding:10px 0;border-bottom:1px solid var(--border);">
                      <div style="display:flex;justify-content:space-between;">
                        <strong>${escHtml(r.user_name)}</strong>
                        <span style="color:#fbbf24;">${"★".repeat(r.rating)}${"☆".repeat(5 - r.rating)}</span>
                      </div>
                      <p style="font-size:0.88rem;color:var(--text-muted);margin-top:4px;">${escHtml(r.comment)}</p>
                    </div>
                  `
                  )
                  .join("")
              : `<p style="color:var(--text-muted);">Chưa có đánh giá nào.</p>`
          }
        </div>
      </div>
    </div>
  `;

  root.querySelector("#detail-add-cart")?.addEventListener("click", () => {
    const qty = Math.max(1, parseInt(root.querySelector("#detail-qty").value || "1", 10));
    state.addToCart(p, qty);
    showToast(`Đã thêm ${qty} × ${p.name} vào giỏ hàng`, "success");
  });

  root.querySelector("#review-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await apiRequest(`/api/products/${productId}/reviews`, {
        method: "POST",
        body: { rating: Number(fd.get("rating")), comment: fd.get("comment") },
      });
      showToast("Đã gửi đánh giá thành công!", "success");
      await renderProductDetail(root, state, productId, showToast);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
