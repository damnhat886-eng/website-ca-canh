import { apiRequest, compatStatusBadge, escHtml, formatVND } from "./api.js";

const STORAGE_KEY = "aquabio_chat_history";

function formatBotText(raw) {
  return escHtml(raw)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/\n/g, "<br>");
}

export function initChatbot(state, showToast) {
  if (document.getElementById("aquabot-root")) return;

  const wrapper = document.createElement("div");
  wrapper.id = "aquabot-root";
  document.body.appendChild(wrapper);

  let isOpen = false;
  let isLoading = false;
  let messages = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "null") || [
    {
      sender: "bot",
      text: "Xin chào! Mình là **AquaBot** — trợ lý tư vấn cá cảnh & độ tương thích sinh học. Bạn cần chọn cá theo thông số nước hay kiểm tra ghép bể?",
      products: [],
      compatibility: null,
      suggestions: [
        "Bể pH 6.8, 26°C nuôi cá gì?",
        "Cá Betta nuôi chung Bảy Màu được không?",
        "Cá Dĩa nuôi chung Sóc Đầu Đỏ hợp không?",
        "Gợi ý phụ kiện bể mới",
      ],
    },
  ];

  function saveHistory() {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-24)));
  }

  function render() {
    wrapper.innerHTML = `
      ${
        isOpen
          ? `<div class="chatbot-window" role="dialog" aria-label="Trợ lý AquaBot">
               <div class="chatbot-header">
                 <div style="display:flex;align-items:center;gap:10px;">
                   <div class="chatbot-avatar">🤖</div>
                   <div>
                     <div style="font-weight:800;font-size:0.95rem;">AquaBot Tư vấn Sinh học</div>
                     <div style="font-size:0.74rem;color:#7dd3fc;">● Sẵn sàng gợi ý cá &amp; check xung khắc</div>
                   </div>
                 </div>
                 <div style="display:flex;gap:6px;">
                   <button id="chat-clear-btn" class="btn btn-sm btn-outline" title="Làm mới hội thoại">↺</button>
                   <button id="chat-close-btn" class="btn btn-sm btn-outline" title="Thu gọn">✕</button>
                 </div>
               </div>

               <div id="chatbot-messages" class="chatbot-messages">
                 ${messages.map((m) => renderMessage(m)).join("")}
                 ${
                   isLoading
                     ? `<div class="chat-msg bot"><div class="chat-bubble">AquaBot đang phân tích dữ liệu sinh học...</div></div>`
                     : ""
                 }
               </div>

               <form id="chatbot-form" class="chatbot-input-bar">
                 <input id="chatbot-input" class="input" placeholder="Hỏi về pH, nhiệt độ, ghép bể cá..." autocomplete="off" ${
                   isLoading ? "disabled" : ""
                 } />
                 <button type="submit" class="btn btn-primary btn-sm" ${isLoading ? "disabled" : ""}>Gửi</button>
               </form>
             </div>`
          : ""
      }

      <button id="chatbot-fab" class="chatbot-fab" title="Mở trợ lý tư vấn AquaBot">
        <span>💬</span>
        <span>Hỏi AquaBot</span>
      </button>
    `;

    wrapper.querySelector("#chatbot-fab")?.addEventListener("click", () => {
      isOpen = !isOpen;
      render();
      if (isOpen) scrollToBottom();
    });
    wrapper.querySelector("#chat-close-btn")?.addEventListener("click", () => {
      isOpen = false;
      render();
    });
    wrapper.querySelector("#chat-clear-btn")?.addEventListener("click", () => {
      messages = [messages[0]];
      saveHistory();
      render();
    });

    wrapper.querySelectorAll("[data-chat-suggest]").forEach((btn) => {
      btn.addEventListener("click", () => sendMessage(btn.dataset.chatSuggest));
    });

    wrapper.querySelector("#chatbot-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const input = wrapper.querySelector("#chatbot-input");
      const text = input.value.trim();
      if (!text || isLoading) return;
      input.value = "";
      sendMessage(text);
    });
  }

  function renderMessage(m) {
    if (m.sender === "user") {
      return `<div class="chat-msg user"><div class="chat-bubble user">${escHtml(m.text)}</div></div>`;
    }
    const badge = m.compatibility ? compatStatusBadge(m.compatibility.overall_status) : null;
    return `
      <div class="chat-msg bot">
        <div class="chat-bubble">
          ${badge ? `<div style="margin-bottom:6px;"><span class="pill ${badge.cls}">${badge.text}</span></div>` : ""}
          <div>${formatBotText(m.text)}</div>
          ${
            m.products?.length
              ? `<div class="chat-products">
                   ${m.products
                     .map(
                       (p) => `
                       <div class="chat-product-item">
                         <img src="${escHtml(p.image_url)}" alt="${escHtml(p.name)}" data-nav="#/product/${p.id}" style="cursor:pointer;" />
                         <div style="flex:1;min-width:0;">
                           <div class="chat-prod-name" data-nav="#/product/${p.id}">${escHtml(p.name)}</div>
                           <div style="font-size:0.74rem;color:#38bdf8;font-weight:700;">${formatVND(p.price)}</div>
                         </div>
                         <button class="btn btn-sm btn-primary" data-add-cart="${p.id}">+ Giỏ</button>
                       </div>
                     `
                     )
                     .join("")}
                 </div>`
              : ""
          }
          ${
            m.suggestions?.length
              ? `<div class="chat-suggestions">
                   ${m.suggestions
                     .map((s) => `<button type="button" class="chat-chip" data-chat-suggest="${escHtml(s)}">${escHtml(s)}</button>`)
                     .join("")}
                 </div>`
              : ""
          }
        </div>
      </div>
    `;
  }

  function scrollToBottom() {
    const box = wrapper.querySelector("#chatbot-messages");
    if (box) box.scrollTop = box.scrollHeight;
  }

  async function sendMessage(text) {
    messages.push({ sender: "user", text });
    isLoading = true;
    saveHistory();
    render();
    scrollToBottom();

    try {
      let res;
      try {
        res = await apiRequest("/api/chat", {
          method: "POST",
          body: { message: text },
        });
      } catch (firstErr) {
        // Retry once after 1.5s in case Render free instance is waking up or finishing redeploy
        await new Promise((r) => setTimeout(r, 1500));
        res = await apiRequest("/api/chat", {
          method: "POST",
          body: { message: text },
        });
      }
      messages.push({
        sender: "bot",
        text: res.reply,
        products: res.products || [],
        compatibility: res.compatibility || null,
        suggestions: res.suggestions || [],
      });
    } catch (err) {
      showToast(err.message, "error");
      messages.push({
        sender: "bot",
        text: `Không kết nối được máy chủ tư vấn (${err.message}). Nếu Render vừa ngủ hoặc đang deploy lại, bạn đợi vài giây rồi bấm Gửi lại nhé!`,
        products: [],
        suggestions: [text],
      });
    } finally {
      isLoading = false;
      saveHistory();
      render();
      scrollToBottom();
    }
  }

  render();
}
