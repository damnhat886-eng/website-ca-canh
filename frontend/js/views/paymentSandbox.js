import { apiRequest, escHtml, formatVND } from "../api.js";

export async function renderPaymentSandbox(root, state, queryStr, showToast) {
  const params = new URLSearchParams(queryStr || "");
  const orderId = Number(params.get("orderId") || 0);
  const method = (params.get("method") || "VNPAY").toUpperCase();
  const amount = Number(params.get("amount") || 0);
  const txnRef = params.get("ref") || `${method}${String(orderId).padStart(6, "0")}`;
  const sig = params.get("sig") || "SANDBOX";

  const isMomo = method === "MOMO";
  const brandColor = isMomo ? "#d82d8b" : "#005baa";
  const brandName = isMomo ? "MoMo E-Wallet Sandbox" : "VNPay QR / ATM Sandbox";

  root.innerHTML = `
    <div class="container" style="max-width:620px;">
      <div class="card" style="border-top:5px solid ${brandColor};">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
          <div>
            <span class="pill pill-info">Môi trường Kiểm thử (Sandbox)</span>
            <h2 style="margin-top:6px;color:#fff;">${brandName}</h2>
          </div>
          <div style="font-size:2rem;">${isMomo ? "💜" : "🏦"}</div>
        </div>

        <div class="alert alert-info" style="font-size:0.88rem;">
          Đây là cổng thanh toán mô phỏng phục vụ đồ án (PI 3.4). Không phát sinh giao dịch tiền thật.
        </div>

        <div style="background:rgba(6,19,37,0.7);border-radius:12px;padding:16px;margin-bottom:18px;">
          <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
            <span style="color:var(--text-muted);">Mã đơn hàng:</span>
            <strong>#${orderId}</strong>
          </div>
          <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
            <span style="color:var(--text-muted);">Mã tham chiếu giao dịch:</span>
            <code>${escHtml(txnRef)}</code>
          </div>
          <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
            <span style="color:var(--text-muted);">Chữ ký bảo mật (HMAC):</span>
            <code>${escHtml(sig)}</code>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:1.25rem;font-weight:800;padding-top:10px;border-top:1px solid var(--border);">
            <span>Số tiền thanh toán:</span>
            <span style="color:#38bdf8;">${formatVND(amount)}</span>
          </div>
        </div>

        <div style="text-align:center;margin-bottom:20px;">
          <svg width="140" height="140" viewBox="0 0 100 100" style="background:#fff;padding:10px;border-radius:12px;">
            <rect x="6" y="6" width="24" height="24" fill="${brandColor}"/>
            <rect x="70" y="6" width="24" height="24" fill="${brandColor}"/>
            <rect x="6" y="70" width="24" height="24" fill="${brandColor}"/>
            <rect x="12" y="12" width="12" height="12" fill="#fff"/>
            <rect x="76" y="12" width="12" height="12" fill="#fff"/>
            <rect x="12" y="76" width="12" height="12" fill="#fff"/>
            <rect x="38" y="38" width="24" height="24" fill="#0b1f3a"/>
            <rect x="44" y="12" width="12" height="12" fill="#0b1f3a"/>
            <rect x="44" y="76" width="12" height="12" fill="#0b1f3a"/>
            <rect x="72" y="44" width="18" height="14" fill="${brandColor}"/>
          </svg>
          <div style="font-size:0.82rem;color:var(--text-muted);margin-top:8px;">
            Quét mã hoặc nhấn nút xác nhận bên dưới để mô phỏng phản hồi IPN từ cổng thanh toán.
          </div>
        </div>

        <div style="display:flex;gap:12px;">
          <button id="sandbox-fail-btn" class="btn btn-danger" style="flex:1;">✕ Hủy / Thanh toán thất bại</button>
          <button id="sandbox-ok-btn" class="btn btn-accent" style="flex:1.4;">✓ Xác nhận thanh toán thành công</button>
        </div>
      </div>
    </div>
  `;

  async function triggerCallback(action) {
    try {
      const res = await apiRequest("/api/payments/sandbox/callback", {
        method: "POST",
        body: { order_id: orderId, action },
      });
      showToast(res.message, action === "SUCCESS" ? "success" : "error");
      window.location.hash = "#/orders";
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  root.querySelector("#sandbox-ok-btn").addEventListener("click", () => triggerCallback("SUCCESS"));
  root.querySelector("#sandbox-fail-btn").addEventListener("click", () => triggerCallback("FAIL"));
}
