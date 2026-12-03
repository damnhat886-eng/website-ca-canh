const API_BASE = "";

export function getToken() {
  return localStorage.getItem("aquabio_token") || "";
}

export function setToken(token) {
  if (token) localStorage.setItem("aquabio_token", token);
  else localStorage.removeItem("aquabio_token");
}

export async function apiRequest(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method: options.method || "GET",
    headers,
    body: options.body ? (typeof options.body === "string" ? options.body : JSON.stringify(options.body)) : undefined,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Lỗi HTTP ${res.status}`);
  }
  return data;
}

export function formatVND(amount) {
  return new Intl.NumberFormat("vi-VN").format(Math.round(Number(amount || 0))) + " ₫";
}

export function temperamentBadge(t) {
  const map = {
    PEACEFUL: { text: "Hiền lành", cls: "pill-success" },
    SEMI_AGGRESSIVE: { text: "Bán hung dữ", cls: "pill-warning" },
    AGGRESSIVE: { text: "Hung dữ", cls: "pill-danger" },
  };
  return map[t] || { text: t || "Không rõ", cls: "pill-info" };
}

export function compatStatusBadge(status) {
  const map = {
    COMPATIBLE: { text: "Tương thích tốt", cls: "pill-success" },
    WARNING: { text: "Cảnh báo nhẹ", cls: "pill-warning" },
    INCOMPATIBLE: { text: "Xung khắc", cls: "pill-danger" },
  };
  return map[status] || { text: status, cls: "pill-info" };
}

export function orderStatusBadge(status) {
  const map = {
    PENDING: { text: "Chờ duyệt", cls: "pill-warning" },
    CONFIRMED: { text: "Đã xác nhận", cls: "pill-info" },
    SHIPPING: { text: "Đang giao", cls: "pill-info" },
    COMPLETED: { text: "Hoàn tất", cls: "pill-success" },
    CANCELLED: { text: "Đã hủy", cls: "pill-danger" },
  };
  return map[status] || { text: status, cls: "pill-info" };
}

export function paymentStatusBadge(status) {
  const map = {
    UNPAID: { text: "Chưa thanh toán", cls: "pill-warning" },
    PAID: { text: "Đã thanh toán", cls: "pill-success" },
    FAILED: { text: "Thất bại", cls: "pill-danger" },
    REFUNDED: { text: "Đã hoàn tiền", cls: "pill-info" },
  };
  return map[status] || { text: status, cls: "pill-info" };
}

export function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
