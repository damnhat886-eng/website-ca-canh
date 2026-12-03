import { apiRequest, compatStatusBadge, escHtml, formatVND, temperamentBadge } from "../api.js";

export async function renderAdvisor(root, state, showToast) {
  root.innerHTML = `<div class="container"><div class="card">Đang tải dữ liệu các loài cá cảnh...</div></div>`;
  const fishRes = await apiRequest("/api/products?type=FISH&sort=id_asc");
  const allFish = fishRes.products;

  // Pre-seed two contrasting/popular species if user hasn't picked any yet so page is immediately rich
  if (state.advisorIds.length === 0 && allFish.length >= 2) {
    state.advisorIds = [allFish[0].id, allFish[7]?.id || allFish[1].id];
    state.saveAdvisor();
  }

  root.innerHTML = `
    <div class="container">
      <div class="section-header" style="margin-top:0;">
        <div>
          <h2>⚖️ Công cụ Kiểm tra Độ Tương Thích &amp; Tư Vấn Nuôi Chung</h2>
          <p style="color:var(--text-muted);font-size:0.9rem;">
            Chọn từ 2 loài cá trở lên để hệ thống đối chiếu Ma trận quy tắc, dải pH, nhiệt độ, tập tính và gợi ý phụ kiện thủy sinh đi kèm.
          </p>
        </div>
        <div style="display:flex;gap:8px;">
          <button id="advisor-clear-btn" class="btn btn-sm btn-outline">Xóa danh sách chọn</button>
          <button id="advisor-add-all-cart" class="btn btn-sm btn-primary">🛒 Thêm các loài đã chọn vào giỏ</button>
        </div>
      </div>

      <div class="grid grid-2" style="align-items:start;">
        <div class="card">
          <h3 style="margin-bottom:10px;">1. Chọn các loài cá muốn thả chung</h3>
          <input id="advisor-search" class="input" placeholder="Tìm nhanh loài cá (Neon, Betta, Dĩa, Vàng, Oscar...)" style="margin-bottom:12px;" />
          <div id="advisor-fish-picker" style="max-height:430px;overflow-y:auto;display:grid;gap:8px;"></div>

          <div style="border-top:1px solid var(--border);margin-top:16px;padding-top:14px;">
            <h4 style="margin-bottom:10px;">2. Thông số bể hiện tại của bạn (Tùy chọn)</h4>
            <div class="grid grid-2">
              <div class="form-group">
                <label>Độ pH bể hiện tại</label>
                <input id="tank-ph-input" class="input" type="number" step="0.1" min="4" max="9.5" placeholder="VD: 6.8" />
              </div>
              <div class="form-group">
                <label>Nhiệt độ bể (°C)</label>
                <input id="tank-temp-input" class="input" type="number" step="0.5" min="10" max="35" placeholder="VD: 26" />
              </div>
            </div>
            <button id="run-compat-btn" class="btn btn-accent" style="width:100%;">🔬 Phân tích tương thích sinh học</button>
          </div>
        </div>

        <div id="advisor-result-panel" class="card">
          <p style="color:var(--text-muted);">Đang phân tích...</p>
        </div>
      </div>
    </div>
  `;

  const pickerEl = root.querySelector("#advisor-fish-picker");
  const searchEl = root.querySelector("#advisor-search");
  const resultEl = root.querySelector("#advisor-result-panel");

  function renderPicker() {
    const q = searchEl.value.trim().toLowerCase();
    const filtered = allFish.filter(
      (f) => !q || f.name.toLowerCase().includes(q) || (f.scientific_name || "").toLowerCase().includes(q)
    );
    pickerEl.innerHTML = filtered
      .map((f) => {
        const selected = state.advisorIds.includes(Number(f.id));
        const tb = temperamentBadge(f.temperament);
        return `
          <label style="display:flex;align-items:center;gap:10px;padding:9px 11px;border-radius:10px;border:1px solid ${
            selected ? "var(--primary-hover)" : "var(--border)"
          };background:${selected ? "rgba(14,165,233,0.14)" : "rgba(6,19,37,0.45)"};cursor:pointer;">
            <input type="checkbox" data-pick-fish="${f.id}" ${selected ? "checked" : ""} />
            <img src="${escHtml(f.image_url)}" style="width:52px;height:36px;border-radius:6px;object-fit:cover;" />
            <div style="flex:1;min-width:0;">
              <div style="font-weight:700;font-size:0.88rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escHtml(f.name)}</div>
              <div style="font-size:0.75rem;color:var(--text-muted);">pH ${f.min_ph}–${f.max_ph} · ${f.min_temp}–${f.max_temp}°C · ${f.max_size_cm}cm</div>
            </div>
            <span class="pill ${tb.cls}" style="font-size:0.7rem;">${tb.text}</span>
          </label>
        `;
      })
      .join("");

    pickerEl.querySelectorAll("[data-pick-fish]").forEach((cb) => {
      cb.addEventListener("change", (e) => {
        const fid = Number(e.target.dataset.pickFish);
        if (e.target.checked) {
          if (!state.advisorIds.includes(fid)) state.advisorIds.push(fid);
        } else {
          state.advisorIds = state.advisorIds.filter((id) => id !== fid);
        }
        state.saveAdvisor();
        renderPicker();
        runCheck();
      });
    });
  }

  async function runCheck() {
    const tankPhVal = root.querySelector("#tank-ph-input").value;
    const tankTempVal = root.querySelector("#tank-temp-input").value;
    const res = await apiRequest("/api/compatibility/check", {
      method: "POST",
      body: {
        product_ids: state.advisorIds,
        tank_ph: tankPhVal ? Number(tankPhVal) : null,
        tank_temp: tankTempVal ? Number(tankTempVal) : null,
      },
    });

    const alertCls =
      res.overall_status === "COMPATIBLE"
        ? "alert-success"
        : res.overall_status === "WARNING"
        ? "alert-warning"
        : "alert-danger";
    const badge = compatStatusBadge(res.overall_status);

    resultEl.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <h3>Kết quả kiểm tra (${res.fish_count} loài)</h3>
        <span class="pill ${badge.cls}">${badge.text}</span>
      </div>

      <div class="alert ${alertCls}">
        <strong>${escHtml(res.summary)}</strong>
      </div>

      ${
        res.safe_ph_range && res.safe_temp_range
          ? `<div class="grid grid-2" style="margin-bottom:14px;">
               <div class="stat-card" style="padding:12px;">
                 <div class="stat-label">Dải pH giao thoa an toàn</div>
                 <div style="font-weight:800;font-size:1.1rem;margin-top:4px;color:${res.safe_ph_range.valid ? "#86efac" : "#fca5a5"};">
                   ${res.safe_ph_range.valid ? `${res.safe_ph_range.min} – ${res.safe_ph_range.max}` : "Không có điểm giao nhau!"}
                 </div>
               </div>
               <div class="stat-card" style="padding:12px;">
                 <div class="stat-label">Dải nhiệt độ giao thoa</div>
                 <div style="font-weight:800;font-size:1.1rem;margin-top:4px;color:${res.safe_temp_range.valid ? "#86efac" : "#fca5a5"};">
                   ${res.safe_temp_range.valid ? `${res.safe_temp_range.min} – ${res.safe_temp_range.max}°C` : "Không cùng ngưỡng nhiệt!"}
                 </div>
               </div>
             </div>`
          : ""
      }

      ${
        res.tank_warnings.length
          ? `<div class="alert alert-danger">
               <strong>Cảnh báo thông số bể hiện tại:</strong>
               <ul style="margin:6px 0 0 18px;font-size:0.86rem;">
                 ${res.tank_warnings.map((w) => `<li>${escHtml(w.message)}</li>`).join("")}
               </ul>
             </div>`
          : ""
      }

      <h4 style="margin:12px 0 8px;">Phân tích chi tiết từng cặp loài</h4>
      ${
        res.pair_results.length
          ? `<div style="display:grid;gap:8px;margin-bottom:16px;">
               ${res.pair_results
                 .map((pr) => {
                   const pb = compatStatusBadge(pr.status);
                   return `
                     <div style="padding:10px 12px;border-radius:10px;border:1px solid var(--border);background:rgba(6,19,37,0.5);">
                       <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                         <strong style="font-size:0.9rem;">${escHtml(pr.species_a.name)} ↔ ${escHtml(pr.species_b.name)}</strong>
                         <span class="pill ${pb.cls}">${pb.text}</span>
                       </div>
                       <ul style="margin:6px 0 0 18px;font-size:0.83rem;color:var(--text-muted);">
                         ${pr.reasons.map((r) => `<li>${escHtml(r)}</li>`).join("")}
                       </ul>
                     </div>
                   `;
                 })
                 .join("")}
             </div>`
          : `<p style="color:var(--text-muted);font-size:0.88rem;margin-bottom:14px;">Chọn ít nhất 2 loài cá để phân tích từng cặp.</p>`
      }

      ${
        res.recommended_accessories.length
          ? `<div style="border-top:1px solid var(--border);padding-top:14px;">
               <h4 style="margin-bottom:10px;">🛠️ Phụ kiện thủy sinh gợi ý đi kèm («include»)</h4>
               <div style="display:grid;gap:8px;">
                 ${res.recommended_accessories
                   .map(
                     (acc) => `
                     <div style="display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:10px;background:rgba(19,52,94,0.45);border:1px solid var(--border);">
                       <img src="${escHtml(acc.image_url)}" style="width:52px;height:36px;border-radius:6px;object-fit:cover;" />
                       <div style="flex:1;min-width:0;">
                         <div style="font-weight:700;font-size:0.86rem;">${escHtml(acc.name)}</div>
                         <div style="font-size:0.76rem;color:var(--text-muted);">${escHtml(acc.recommend_reason)}</div>
                       </div>
                       <div style="text-align:right;">
                         <div style="font-weight:700;font-size:0.85rem;color:#38bdf8;">${formatVND(acc.price)}</div>
                         <button class="btn btn-sm btn-primary" data-rec-acc="${acc.id}">+ Giỏ</button>
                       </div>
                     </div>
                   `
                   )
                   .join("")}
               </div>
             </div>`
          : ""
      }
    `;

    resultEl.querySelectorAll("[data-rec-acc]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const acc = res.recommended_accessories.find((a) => Number(a.id) === Number(btn.dataset.recAcc));
        if (acc) {
          state.addToCart(acc, 1);
          showToast(`Đã thêm ${acc.name} vào giỏ hàng`, "success");
        }
      });
    });
  }

  searchEl.addEventListener("input", renderPicker);
  root.querySelector("#run-compat-btn").addEventListener("click", runCheck);
  root.querySelector("#advisor-clear-btn").addEventListener("click", () => {
    state.advisorIds = [];
    state.saveAdvisor();
    renderPicker();
    runCheck();
  });
  root.querySelector("#advisor-add-all-cart").addEventListener("click", () => {
    let added = 0;
    state.advisorIds.forEach((fid) => {
      const fish = allFish.find((f) => Number(f.id) === Number(fid));
      if (fish && fish.stock_quantity > 0) {
        state.addToCart(fish, 1);
        added += 1;
      }
    });
    if (added > 0) showToast(`Đã thêm ${added} loài cá vào giỏ hàng!`, "success");
    else showToast("Chưa có loài cá hợp lệ để thêm vào giỏ.", "error");
  });

  renderPicker();
  await runCheck();
}
