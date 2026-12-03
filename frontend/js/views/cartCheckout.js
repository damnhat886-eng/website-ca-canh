import { apiRequest, compatStatusBadge, escHtml, formatVND } from "../api.js";

export async function renderCart(root, state, showToast) {
  const items = state.cart;
  const total = items.reduce((sum, it) => sum + Number(it.price) * Number(it.quantity), 0);

  let compatReport = null;
  const cartIds = items.map((it) => Number(it.id));
  if (cartIds.length > 0) {
    compatReport = await apiRequest("/api/compatibility/check", {
      method: "POST",
      body: { product_ids: cartIds },
    }).catch(() => null);
  }

  root.innerHTML = `
    <div class="container">
      <div class="section-header" style="margin-top:0;">
        <h2>🛒 Giỏ hàng &amp; Đặt hàng</h2>
        <button class="btn btn-sm btn-outline" data-nav="#/catalog">← Tiếp tục mua sắm</button>
      </div>

      ${
        !items.length
          ? `<div class="card" style="text-align:center;padding:40px;">
               <h3 style="margin-bottom:8px;">Giỏ hàng của bạn đang trống</h3>
               <p style="color:var(--text-muted);margin-bottom:16px;">Hãy chọn các loài cá cảnh hoặc phụ kiện thủy sinh từ danh mục.</p>
               <button class="btn btn-primary" data-nav="#/catalog">Khám phá sản phẩm ngay</button>
             </div>`
          : `
            ${renderCompatAlertBox(compatReport)}
            <div class="grid grid-2" style="align-items:start;">
              <div class="card">
                <h3 style="margin-bottom:12px;">Sản phẩm trong giỏ (${items.length})</h3>
                <div style="display:grid;gap:12px;">
                  ${items
                    .map(
                      (it) => `
                      <div style="display:flex;align-items:center;gap:12px;padding-bottom:12px;border-bottom:1px solid var(--border);">
                        <img src="${escHtml(it.image_url)}" style="width:76px;height:52px;border-radius:8px;object-fit:cover;" />
                        <div style="flex:1;min-width:0;">
                          <div style="font-weight:700;cursor:pointer;" data-nav="#/product/${it.id}">${escHtml(it.name)}</div>
                          <div style="font-size:0.85rem;color:#38bdf8;">${formatVND(it.price)}</div>
                        </div>
                        <div style="display:flex;align-items:center;gap:6px;">
                          <button class="btn btn-sm btn-outline" data-qty-delta="-1" data-pid="${it.id}">-</button>
                          <span style="min-width:26px;text-align:center;font-weight:700;">${it.quantity}</span>
                          <button class="btn btn-sm btn-outline" data-qty-delta="1" data-pid="${it.id}">+</button>
                        </div>
                        <button class="btn btn-sm btn-danger" data-remove-pid="${it.id}">✕</button>
                      </div>
                    `
                    )
                    .join("")}
                </div>

                ${
                  compatReport && compatReport.recommended_accessories?.length
                    ? `<div style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border);">
                         <h4 style="margin-bottom:8px;">🛠️ Gợi ý phụ kiện phù hợp cho bể cá trong giỏ</h4>
                         <div style="display:grid;gap:8px;">
                           ${compatReport.recommended_accessories
                             .slice(0, 3)
                             .map(
                               (acc) => `
                               <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px;border-radius:8px;background:rgba(6,19,37,0.5);">
                                 <div>
                                   <div style="font-size:0.85rem;font-weight:700;">${escHtml(acc.name)}</div>
                                   <div style="font-size:0.75rem;color:var(--text-muted);">${escHtml(acc.recommend_reason)}</div>
                                 </div>
                                 <button class="btn btn-sm btn-accent" data-upsell-id="${acc.id}">+ ${formatVND(acc.price)}</button>
                               </div>
                             `
                             )
                             .join("")}
                         </div>
                       </div>`
                    : ""
                }
              </div>

              <div class="card">
                <h3 style="margin-bottom:14px;">Thông tin đặt hàng &amp; Thanh toán</h3>
                ${
                  state.user
                    ? `<form id="checkout-form">
                         <div class="form-group">
                           <label>Người nhận</label>
                           <input class="input" value="${escHtml(state.user.full_name)} (${escHtml(state.user.phone || "Chưa có SĐT")})" disabled />
                         </div>
                         <div class="form-group">
                           <label>Địa chỉ giao hàng</label>
                           <textarea name="shipping_address" rows="2" required placeholder="Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố...">${escHtml(
                             state.user.address || ""
                           )}</textarea>
                         </div>
                         <div class="form-group">
                           <label>Phương thức thanh toán</label>
                           <select name="payment_method">
                             <option value="COD">COD — Thanh toán khi nhận hàng</option>
                             <option value="VNPAY">VNPay Sandbox — Cổng thanh toán QR / Thẻ nội địa</option>
                             <option value="MOMO">MoMo Sandbox — Ví điện tử MoMo</option>
                           </select>
                         </div>
                         <div style="display:flex;justify-content:space-between;font-size:1.15rem;font-weight:800;margin:14px 0;padding-top:12px;border-top:1px solid var(--border);">
                           <span>Tổng thanh toán:</span>
                           <span style="color:#38bdf8;">${formatVND(total)}</span>
                         </div>
                         <button type="submit" class="btn btn-primary" style="width:100%;">Xác nhận đặt hàng</button>
                       </form>`
                    : `<div class="alert alert-info">
                         Bạn cần đăng nhập tài khoản Khách hàng để đặt hàng và theo dõi vận chuyển cá sống.
                       </div>
                       <button class="btn btn-primary" style="width:100%;" data-nav="#/auth">Đăng nhập / Đăng ký để đặt hàng</button>`
                }
              </div>
            </div>
          `
      }
    </div>
  `;

  function renderCompatAlertBox(rep) {
    if (!rep || rep.fish_count < 1) return "";
    if (rep.fish_count === 1) {
      return `<div class="alert alert-info">🐠 Trong giỏ có <strong>${escHtml(
        rep.fishes[0].name
      )}</strong>. Hãy đảm bảo thông số bể đạt pH ${rep.fishes[0].min_ph}–${rep.fishes[0].max_ph}, nhiệt độ ${rep.fishes[0].min_temp}–${
        rep.fishes[0].max_temp
      }°C.</div>`;
    }
    const cls =
      rep.overall_status === "COMPATIBLE"
        ? "alert-success"
        : rep.overall_status === "WARNING"
        ? "alert-warning"
        : "alert-danger";
    const badge = compatStatusBadge(rep.overall_status);
    const conflictPairs = rep.pair_results.filter((p) => p.status !== "COMPATIBLE");

    return `
      <div class="alert ${cls}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <strong>⚠️ Kiểm tra xung khắc tự động trong giỏ hàng («include»): ${escHtml(rep.summary)}</strong>
          <span class="pill ${badge.cls}">${badge.text}</span>
        </div>
        ${
          conflictPairs.length
            ? `<ul style="margin:8px 0 0 18px;font-size:0.88rem;">
                 ${conflictPairs
                   .map((pr) => `<li><strong>${escHtml(pr.species_a.name)} ↔ ${escHtml(pr.species_b.name)}:</strong> ${escHtml(pr.reasons.join(" "))}</li>`)
                   .join("")}
               </ul>`
            : ""
        }
      </div>
    `;
  }

  root.querySelectorAll("[data-qty-delta]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.updateCartQty(Number(btn.dataset.pid), Number(btn.dataset.qtyDelta));
      renderCart(root, state, showToast);
    });
  });

  root.querySelectorAll("[data-remove-pid]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.removeFromCart(Number(btn.dataset.removePid));
      renderCart(root, state, showToast);
    });
  });

  root.querySelectorAll("[data-upsell-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const acc = compatReport?.recommended_accessories?.find((a) => Number(a.id) === Number(btn.dataset.upsellId));
      if (acc) {
        state.addToCart(acc, 1);
        showToast(`Đã thêm ${acc.name} vào giỏ`, "success");
        renderCart(root, state, showToast);
      }
    });
  });

  root.querySelector("#checkout-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await apiRequest("/api/orders", {
        method: "POST",
        body: {
          items: state.cart.map((it) => ({ product_id: it.id, quantity: it.quantity })),
          shipping_address: fd.get("shipping_address"),
          payment_method: fd.get("payment_method"),
        },
      });
      state.clearCart();
      if (res.payment && res.payment.sandbox_url) {
        showToast("Đơn hàng đã tạo! Đang chuyển tới cổng thanh toán Sandbox...", "success");
        window.location.hash = res.payment.sandbox_url;
      } else {
        showToast(`Đặt hàng thành công (#${res.order.id})!`, "success");
        window.location.hash = "#/orders";
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
