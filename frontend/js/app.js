import { apiRequest, escHtml, getToken, setToken } from "./api.js";
import { initChatbot } from "./chatbot.js";
import { renderHome } from "./views/home.js";
import { renderCatalog } from "./views/catalog.js";
import { renderProductDetail } from "./views/productDetail.js";
import { renderAdvisor } from "./views/advisor.js";
import { renderCart } from "./views/cartCheckout.js";
import { renderPaymentSandbox } from "./views/paymentSandbox.js";
import { renderAuth, renderOrdersAndProfile } from "./views/authOrders.js";
import { renderAdmin } from "./views/admin.js";

const state = {
  user: null,
  cart: JSON.parse(localStorage.getItem("aquabio_cart") || "[]"),
  advisorIds: JSON.parse(localStorage.getItem("aquabio_advisor") || "[]"),
  adminTab: "stats",

  saveCart() {
    localStorage.setItem("aquabio_cart", JSON.stringify(this.cart));
    renderNavbar();
  },
  saveAdvisor() {
    localStorage.setItem("aquabio_advisor", JSON.stringify(this.advisorIds));
    renderNavbar();
  },
  addToCart(product, qty = 1) {
    const existing = this.cart.find((c) => Number(c.id) === Number(product.id));
    if (existing) {
      existing.quantity = Math.min(Number(product.stock_quantity || 999), Number(existing.quantity) + qty);
    } else {
      this.cart.push({
        id: Number(product.id),
        name: product.name,
        price: Number(product.price),
        image_url: product.image_url,
        stock_quantity: Number(product.stock_quantity || 99),
        quantity: qty,
      });
    }
    this.saveCart();
  },
  updateCartQty(pid, delta) {
    const item = this.cart.find((c) => Number(c.id) === Number(pid));
    if (!item) return;
    item.quantity += delta;
    if (item.quantity <= 0) {
      this.cart = this.cart.filter((c) => Number(c.id) !== Number(pid));
    }
    this.saveCart();
  },
  removeFromCart(pid) {
    this.cart = this.cart.filter((c) => Number(c.id) !== Number(pid));
    this.saveCart();
  },
  clearCart() {
    this.cart = [];
    this.saveCart();
  },
};

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

function renderNavbar() {
  const nav = document.getElementById("navbar");
  const hash = window.location.hash || "#/";
  const cartCount = state.cart.reduce((s, it) => s + Number(it.quantity), 0);

  nav.innerHTML = `
    <div class="container nav-inner">
      <div class="brand" style="cursor:pointer;" data-nav="#/">
        <div class="brand-badge">🐠</div>
        <div>
          AquaBioShop
          <small>Cá cảnh &amp; Tư vấn Sinh học</small>
        </div>
      </div>

      <nav class="nav-links">
        <span class="nav-link ${hash === "#/" ? "active" : ""}" data-nav="#/">Trang chủ</span>
        <span class="nav-link ${hash.startsWith("#/catalog") ? "active" : ""}" data-nav="#/catalog">Sản phẩm</span>
        <span class="nav-link ${hash.startsWith("#/advisor") ? "active" : ""}" data-nav="#/advisor">
          ⚖️ Kiểm tra Tương thích ${state.advisorIds.length ? `<span class="badge-count" style="background:var(--accent);">${state.advisorIds.length}</span>` : ""}
        </span>
        ${state.user?.role === "ADMIN" ? `<span class="nav-link ${hash.startsWith("#/admin") ? "active" : ""}" data-nav="#/admin">🛡️ Quản trị</span>` : ""}
      </nav>

      <div class="nav-actions">
        <button class="btn btn-sm btn-outline" data-nav="#/cart">
          🛒 Giỏ hàng <span class="badge-count">${cartCount}</span>
        </button>
        ${
          state.user
            ? `<button class="btn btn-sm btn-outline" data-nav="#/orders">👤 ${escHtml(state.user.full_name.split(" ").slice(-1)[0])}</button>
               <button id="logout-btn" class="btn btn-sm btn-danger">Thoát</button>`
            : `<button class="btn btn-sm btn-primary" data-nav="#/auth">Đăng nhập</button>`
        }
      </div>
    </div>
  `;

  nav.querySelector("#logout-btn")?.addEventListener("click", () => {
    setToken("");
    state.user = null;
    showToast("Đã đăng xuất.", "info");
    renderNavbar();
    route();
  });
}

function renderFooter() {
  document.getElementById("footer").innerHTML = `
    <div class="container" style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;">
      <div>
        <strong>AquaBioShop</strong> — Đề tài H01: Website kinh doanh cá cảnh tích hợp mô hình gợi ý sản phẩm theo điều kiện môi trường nuôi.
      </div>
      <div>
        Sinh viên thực hiện: <strong>Đàm Long Nhật (DTC235200566)</strong> · GVHD: <strong>ThS. Trần Duy Minh</strong> · ICTU
      </div>
    </div>
  `;
}

async function route() {
  renderNavbar();
  const root = document.getElementById("main-content");
  const rawHash = window.location.hash || "#/";
  const [pathPart, queryStr] = rawHash.slice(1).split("?");
  const path = pathPart || "/";

  try {
    if (path === "/" || path === "") {
      await renderHome(root, state);
    } else if (path === "/catalog") {
      await renderCatalog(root, state, queryStr);
    } else if (path.startsWith("/product/")) {
      const pid = Number(path.split("/")[2]);
      await renderProductDetail(root, state, pid, showToast);
    } else if (path === "/advisor") {
      await renderAdvisor(root, state, showToast);
    } else if (path === "/cart") {
      await renderCart(root, state, showToast);
    } else if (path === "/payment-sandbox") {
      await renderPaymentSandbox(root, state, queryStr, showToast);
    } else if (path === "/auth") {
      await renderAuth(root, state, showToast);
    } else if (path === "/orders") {
      await renderOrdersAndProfile(root, state, showToast);
    } else if (path === "/admin") {
      await renderAdmin(root, state, showToast);
    } else {
      window.location.hash = "#/";
    }
  } catch (err) {
    root.innerHTML = `<div class="container"><div class="alert alert-danger">Lỗi tải trang: ${escHtml(err.message)}</div></div>`;
  }
}

// Global delegated click handlers for navigation, quick add-to-cart, and advisor toggle
document.addEventListener("click", async (e) => {
  const navEl = e.target.closest("[data-nav]");
  if (navEl) {
    window.location.hash = navEl.dataset.nav;
    return;
  }

  const cartBtn = e.target.closest("[data-add-cart]");
  if (cartBtn) {
    const pid = Number(cartBtn.dataset.addCart);
    try {
      const detail = await apiRequest(`/api/products/${pid}`);
      state.addToCart(detail.product, 1);
      showToast(`Đã thêm ${detail.product.name} vào giỏ hàng`, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
    return;
  }

  const advBtn = e.target.closest("[data-toggle-advisor]");
  if (advBtn) {
    const pid = Number(advBtn.dataset.toggleAdvisor);
    if (state.advisorIds.includes(pid)) {
      state.advisorIds = state.advisorIds.filter((id) => id !== pid);
      showToast("Đã bỏ khỏi danh sách kiểm tra tương thích", "info");
    } else {
      state.advisorIds.push(pid);
      showToast("Đã thêm vào Công cụ Kiểm tra Tương thích!", "success");
    }
    state.saveAdvisor();
    // Refresh button text inline if on catalog/home
    const isSelected = state.advisorIds.includes(pid);
    if (advBtn.textContent.includes("Ghép bể") || advBtn.textContent.includes("Đã chọn")) {
      advBtn.className = `btn btn-sm ${isSelected ? "btn-accent" : "btn-outline"}`;
      advBtn.textContent = isSelected ? "✓ Đã chọn" : "⚖️ Ghép bể";
    }
  }
});

async function bootstrap() {
  if (getToken()) {
    try {
      const me = await apiRequest("/api/auth/me");
      state.user = me.user;
    } catch {
      setToken("");
      state.user = null;
    }
  }
  renderFooter();
  initChatbot(state, showToast);
  window.addEventListener("hashchange", route);
  await route();
}

bootstrap();
