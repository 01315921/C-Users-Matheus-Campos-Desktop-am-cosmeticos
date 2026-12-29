/* ==========================================================================
   A&M COSMÉTICOS — Admin Panel Controller
   ========================================================================== */

let authToken = localStorage.getItem("am_admin_token") || "";
let currentUser = null;
let productsCache = [];
let ordersCache = [];
let usersCache = [];
let flashSalesCache = [];
let storeSettings = {};

const fmtBRL = (v) =>
  Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

const esc = (s) =>
  String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("show"), 3000);
}

async function apiFetch(url, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
  if (opts.body && !(opts.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, { ...opts, headers });
  if (res.status === 401) {
    logout();
    throw new Error("Sessão expirada.");
  }
  return res;
}

/* ---------- Auth ---------- */
document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errEl = document.getElementById("loginError");
  errEl.textContent = "";
  const loginVal = document.getElementById("loginEmail").value.trim();
  const res = await fetch("/api/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: loginVal,
      email: loginVal,
      password: document.getElementById("loginPassword").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    errEl.textContent = data.error || "Credenciais inválidas.";
    return;
  }
  authToken = data.token;
  localStorage.setItem("am_admin_token", authToken);
  enterPanel(data.user);
});

async function checkSession() {
  if (!authToken) return;
  try {
    const res = await apiFetch("/api/admin/me");
    if (res.ok) {
      const data = await res.json();
      enterPanel(data.user);
    }
  } catch (_) {}
}

function enterPanel(user) {
  currentUser = user;
  const isAdmin = user.role === "admin" || user.is_admin;
  document.getElementById("loginScreen").classList.add("hidden");
  document.getElementById("adminShell").classList.remove("hidden");
  document.getElementById("welcomeUser").textContent =
    `Olá, ${user.name} (${isAdmin ? "Administrador • ADM" : "Operador • Sem ADM"}). Gerencie a A&M Cosméticos.`;
  document.getElementById("navSettingsBtn").classList.toggle("hidden", !isAdmin);
  document.getElementById("teamUsersSection").classList.toggle("hidden", !isAdmin);
  loadDashboard();
  if (isAdmin) {
    loadSettings();
    checkLocalDeployAvailability();
  }
}

let deployStatus = { enabled: false, has_token: false, token_url: "" };

async function checkLocalDeployAvailability() {
  try {
    const res = await apiFetch("/api/admin/deploy/status");
    if (!res.ok) return;
    deployStatus = await res.json();
    document.getElementById("btnDeployRender").classList.toggle("hidden", !deployStatus.enabled);
  } catch (_) {}
}

function openDeployModal() {
  const body = document.getElementById("deployModalBody");
  if (deployStatus.has_token) {
    body.innerHTML = `
      <p style="font-size:0.88rem; color:var(--ink-soft); margin-top:0;">
        Seu GitHub já está conectado! Clique abaixo para enviar automaticamente os arquivos atualizados para o GitHub e disparar o deploy no <strong>Render</strong>.
      </p>
      <div id="deployLogBox" style="margin:14px 0;"></div>
      <div style="display:flex; gap:10px; flex-wrap:wrap;">
        <button class="btn btn-primary" id="btnRunDeployNow" onclick="triggerDeployNow()" style="flex:1;">🚀 Publicar Agora no Render</button>
        <button class="btn btn-outline btn-sm" onclick="deployStatus.has_token=false; openDeployModal();">Trocar Token</button>
      </div>`;
  } else {
    body.innerHTML = `
      <p style="font-size:0.86rem; color:var(--ink-soft); margin-top:0;">
        <strong>Configuração única (15 segundos):</strong> gere seu token do GitHub clicando no botão abaixo, copie o código (<code>ghp_...</code>) e cole aqui. Nas próximas vezes será só 1 clique!
      </p>
      <a href="${esc(deployStatus.token_url)}" target="_blank" rel="noopener" class="btn btn-soft" style="width:100%; margin-bottom:14px;">
        1. Abrir GitHub e Gerar Token ↗
      </a>
      <div class="field">
        <label>2. Cole aqui o código gerado (ghp_...)</label>
        <input type="password" id="deployTokenInput" placeholder="ghp_..." />
      </div>
      <div id="deployLogBox" style="margin:10px 0;"></div>
      <button class="btn btn-primary" id="btnRunDeployNow" onclick="triggerDeployNow()" style="width:100%;">
        3. Salvar e Publicar Agora no Render 🚀
      </button>`;
  }
  document.getElementById("deployModalBackdrop").classList.add("open");
}

async function triggerDeployNow() {
  const btn = document.getElementById("btnRunDeployNow");
  const log = document.getElementById("deployLogBox");
  const tokenInput = document.getElementById("deployTokenInput");
  const tokenVal = tokenInput ? tokenInput.value.trim() : "";

  if (!deployStatus.has_token && !tokenVal) {
    log.innerHTML = `<div style="color:var(--danger); font-size:0.82rem;">Cole o token do GitHub (ghp_...) antes de publicar.</div>`;
    return;
  }

  btn.disabled = true;
  btn.textContent = "Enviando arquivos para GitHub e Render...";
  log.innerHTML = `<div style="padding:12px; border-radius:12px; background:var(--bg); font-size:0.82rem;">Sincronizando arquivos atualizados...</div>`;

  try {
    const res = await apiFetch("/api/admin/deploy", {
      method: "POST",
      body: JSON.stringify({ github_token: tokenVal }),
    });
    const data = await res.json();
    if (!res.ok) {
      btn.disabled = false;
      btn.textContent = "Tentar Novamente";
      log.innerHTML = `<div style="padding:12px; border-radius:12px; background:var(--danger-soft); color:var(--danger); font-size:0.82rem;">${esc(data.error || "Erro ao publicar.")}</div>`;
      return;
    }

    deployStatus.has_token = true;
    const filesHtml = (data.changed_files || []).length
      ? `<div style="margin-top:8px; font-size:0.76rem; color:var(--ink-soft);"><strong>Arquivos enviados:</strong><br/>${data.changed_files.map((f) => `• ${esc(f)}`).join("<br/>")}</div>`
      : "";
    log.innerHTML = `
      <div style="padding:14px; border-radius:12px; background:var(--sage-soft); color:var(--sage); font-size:0.84rem;">
        <strong>✓ ${esc(data.message)}</strong> (Commit ${esc(data.commit_sha)})
        ${filesHtml}
      </div>
      <a href="https://dashboard.render.com/" target="_blank" rel="noopener" class="btn btn-outline btn-sm" style="margin-top:10px; width:100%;">Acompanhar no Painel do Render ↗</a>`;
    btn.disabled = false;
    btn.textContent = "🚀 Publicar Novamente";
    showToast("Deploy enviado para o Render!");
  } catch (err) {
    btn.disabled = false;
    btn.textContent = "Tentar Novamente";
    log.innerHTML = `<div style="color:var(--danger); font-size:0.82rem;">Erro de conexão com o servidor local.</div>`;
  }
}

async function logout() {
  if (authToken) {
    fetch("/api/admin/logout", { method: "POST", headers: { Authorization: `Bearer ${authToken}` } }).catch(() => {});
  }
  authToken = "";
  localStorage.removeItem("am_admin_token");
  document.getElementById("adminShell").classList.add("hidden");
  document.getElementById("loginScreen").classList.remove("hidden");
}

/* ---------- Tabs ---------- */
function switchTab(tab) {
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  ["dashboard", "orders", "products", "coupons", "flash", "marketing", "users", "settings"].forEach((t) => {
    document.getElementById(`tab-${t}`).classList.toggle("hidden", t !== tab);
  });
  if (tab === "dashboard") loadDashboard();
  if (tab === "orders") loadOrders();
  if (tab === "products") loadProducts();
  if (tab === "coupons") loadCoupons();
  if (tab === "flash") loadFlashSales();
  if (tab === "marketing") loadMarketing();
  if (tab === "users") loadUsers();
  if (tab === "settings") loadSettings();
}

function statusPill(st) {
  const map = {
    recebido: ["Recebido", "pill-amber"],
    preparando: ["Em Preparação", "pill-rose"],
    enviado: ["Enviado", "pill-amber"],
    entregue: ["Entregue", "pill-green"],
    cancelado: ["Cancelado", "pill-red"],
    approved: ["Pago", "pill-green"],
    pending: ["Aguardando", "pill-amber"],
    rejected: ["Recusado", "pill-red"],
  };
  const [label, cls] = map[st] || [st, "pill-rose"];
  return `<span class="pill ${cls}">${label}</span>`;
}

/* ---------- Dashboard ---------- */
async function loadDashboard() {
  const res = await apiFetch("/api/admin/dashboard");
  const d = await res.json();
  const k = d.kpis;

  document.getElementById("kpiGrid").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Faturamento Total</div>
      <div class="kpi-value">${fmtBRL(k.total_revenue)}</div>
      <div class="kpi-sub">Pago: ${fmtBRL(k.paid_revenue)}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Pedidos Recebidos</div>
      <div class="kpi-value">${k.total_orders}</div>
      <div class="kpi-sub">${k.pending_fulfillment} para preparar/enviar</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Ticket Médio</div>
      <div class="kpi-value">${fmtBRL(k.avg_ticket)}</div>
      <div class="kpi-sub">${k.products_count} produtos ativos</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Clube VIP (Leads)</div>
      <div class="kpi-value">${k.newsletter_count}</div>
      <div class="kpi-sub">Prontos p/ campanhas</div>
    </div>`;

  document.getElementById("dashRecentOrders").innerHTML = `
    <table>
      <thead><tr><th>Pedido</th><th>Cliente</th><th>Total</th><th>Pagamento</th><th>Entrega</th></tr></thead>
      <tbody>
        ${(d.recent_orders || []).map((o) => `
          <tr style="cursor:pointer;" onclick="switchTab('orders')">
            <td><strong>${esc(o.order_code)}</strong><div style="font-size:0.72rem; color:var(--ink-muted);">${esc(o.created_at)}</div></td>
            <td>${esc(o.customer_name)}<div style="font-size:0.72rem; color:var(--ink-muted);">${esc(o.shipping_city)}/${esc(o.shipping_state)}</div></td>
            <td><strong>${fmtBRL(o.total)}</strong></td>
            <td>${statusPill(o.payment_status)}</td>
            <td>${statusPill(o.order_status)}</td>
          </tr>`).join("")}
      </tbody>
    </table>`;

  const maxRev = Math.max(1, ...(d.by_category || []).map((c) => c.revenue));
  document.getElementById("dashCategoryChart").innerHTML = (d.by_category || [])
    .map(
      (c) => `
    <div class="bar-row">
      <div class="bar-meta"><strong>${esc(c.category)}</strong><span>${fmtBRL(c.revenue)} (${c.units} un.)</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${Math.max(6, (c.revenue / maxRev) * 100)}%"></div></div>
    </div>`
    )
    .join("");

  document.getElementById("dashLowStock").innerHTML = (d.low_stock || []).length
    ? d.low_stock
        .map(
          (p) => `
      <div style="display:flex; justify-content:space-between; align-items:center; padding:7px 0; border-bottom:1px solid #F4EAE7; font-size:0.82rem;">
        <span>${esc(p.name)}</span>
        <span class="pill ${p.stock <= 10 ? "pill-red" : "pill-amber"}">${p.stock} un.</span>
      </div>`
        )
        .join("")
    : `<p style="font-size:0.82rem; color:var(--sage);">Estoque saudável em todos os produtos!</p>`;
}

/* ---------- Products CRUD ---------- */
async function loadProducts() {
  const res = await apiFetch("/api/admin/products");
  const data = await res.json();
  productsCache = data.products || [];

  document.getElementById("productsTableWrap").innerHTML = `
    <table>
      <thead><tr><th>Produto</th><th>Categoria</th><th>Preço</th><th>Custo / Margem</th><th>Estoque</th><th>Status</th><th>Ações</th></tr></thead>
      <tbody>
        ${productsCache
          .map((p) => {
            const margin = p.price > 0 && p.cost_price > 0 ? Math.round(((p.price - p.cost_price) / p.price) * 100) : 0;
            return `
          <tr>
            <td>
              <div class="prod-cell">
                <img src="${esc(p.image_url)}" alt="" />
                <div>
                  <strong>${esc(p.name)}</strong>
                  <div style="font-size:0.74rem; color:var(--ink-muted);">${esc(p.olfactory_family)} • ${esc(p.volume_ml)}</div>
                </div>
              </div>
            </td>
            <td>${esc(p.category)}</td>
            <td><strong>${fmtBRL(p.price)}</strong>${p.compare_at_price > p.price ? `<div style="font-size:0.72rem; text-decoration:line-through; color:var(--ink-muted);">${fmtBRL(p.compare_at_price)}</div>` : ""}</td>
            <td>${fmtBRL(p.cost_price)} ${margin ? `<span class="pill pill-green">${margin}%</span>` : ""}</td>
            <td><span class="pill ${p.stock <= 10 ? "pill-red" : p.stock <= 20 ? "pill-amber" : "pill-green"}">${p.stock} un.</span></td>
            <td>${p.active ? `<span class="pill pill-green">Ativo</span>` : `<span class="pill pill-red">Oculto</span>`}</td>
            <td style="white-space:nowrap;">
              <button class="btn btn-soft btn-sm" onclick="openProductModal(${p.id})">Editar</button>
              <button class="btn btn-danger btn-sm" onclick="deleteProduct(${p.id})">Excluir</button>
            </td>
          </tr>`;
          })
          .join("")}
      </tbody>
    </table>`;
}

function openProductModal(productId = null) {
  const p = productId ? productsCache.find((x) => x.id === productId) : null;
  document.getElementById("prodModalTitle").textContent = p ? "Editar Produto" : "Cadastrar Novo Produto";
  document.getElementById("pfId").value = p ? p.id : "";
  document.getElementById("pfName").value = p ? p.name : "";
  document.getElementById("pfCategory").value = p ? p.category : "Body Splash";
  document.getElementById("pfPrice").value = p ? p.price : "";
  document.getElementById("pfCompare").value = p ? p.compare_at_price : "0";
  document.getElementById("pfCost").value = p ? p.cost_price : "0";
  document.getElementById("pfStock").value = p ? p.stock : "25";
  document.getElementById("pfVolume").value = p ? p.volume_ml : "200ml";
  document.getElementById("pfBadge").value = p ? p.badge : "";
  document.getElementById("pfFamily").value = p ? p.olfactory_family : "Floral";
  document.getElementById("pfIntensity").value = p ? p.intensity : "Moderada";
  document.getElementById("pfFixation").value = p ? p.fixation_hours : "6h a 8h";
  document.getElementById("pfOccasion").value = p ? p.occasion : "Dia a dia";
  document.getElementById("pfInspired").value = p ? p.inspired_reference : "";
  document.getElementById("pfTop").value = p ? p.notes_top : "";
  document.getElementById("pfHeart").value = p ? p.notes_heart : "";
  document.getElementById("pfBase").value = p ? p.notes_base : "";
  document.getElementById("pfDesc").value = p ? p.description : "";
  document.getElementById("pfImage").value = p ? p.image_url : "/static/images/prod-baunilha.svg";
  document.getElementById("pfActive").checked = p ? p.active : true;
  document.getElementById("pfFeatured").checked = p ? p.featured : false;
  document.getElementById("pfFile").value = "";
  document.getElementById("productModalBackdrop").classList.add("open");
}

async function uploadProductImage(input) {
  if (!input.files || !input.files[0]) return;
  const fd = new FormData();
  fd.append("file", input.files[0]);
  const res = await apiFetch("/api/admin/upload", { method: "POST", body: fd });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao enviar foto.");
  document.getElementById("pfImage").value = data.url;
  showToast("Foto enviada com sucesso!");
}

async function saveProduct(e) {
  e.preventDefault();
  const id = document.getElementById("pfId").value;
  const payload = {
    name: document.getElementById("pfName").value,
    category: document.getElementById("pfCategory").value,
    price: Number(document.getElementById("pfPrice").value),
    compare_at_price: Number(document.getElementById("pfCompare").value || 0),
    cost_price: Number(document.getElementById("pfCost").value || 0),
    stock: Number(document.getElementById("pfStock").value || 0),
    volume_ml: document.getElementById("pfVolume").value,
    badge: document.getElementById("pfBadge").value,
    olfactory_family: document.getElementById("pfFamily").value,
    intensity: document.getElementById("pfIntensity").value,
    fixation_hours: document.getElementById("pfFixation").value,
    occasion: document.getElementById("pfOccasion").value,
    inspired_reference: document.getElementById("pfInspired").value,
    notes_top: document.getElementById("pfTop").value,
    notes_heart: document.getElementById("pfHeart").value,
    notes_base: document.getElementById("pfBase").value,
    description: document.getElementById("pfDesc").value,
    image_url: document.getElementById("pfImage").value,
    active: document.getElementById("pfActive").checked,
    featured: document.getElementById("pfFeatured").checked,
  };

  const res = await apiFetch(id ? `/api/admin/products/${id}` : "/api/admin/products", {
    method: id ? "PUT" : "POST",
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao salvar produto.");
  closeAdminModal("productModalBackdrop");
  showToast("Produto salvo com sucesso!");
  loadProducts();
}

async function deleteProduct(id) {
  if (!confirm("Deseja realmente excluir este produto do catálogo?")) return;
  await apiFetch(`/api/admin/products/${id}`, { method: "DELETE" });
  showToast("Produto excluído.");
  loadProducts();
}

/* ---------- Orders Management ---------- */
async function loadOrders() {
  const status = document.getElementById("orderStatusFilter").value;
  const res = await apiFetch(`/api/admin/orders?status=${encodeURIComponent(status)}`);
  const data = await res.json();
  ordersCache = data.orders || [];

  document.getElementById("ordersTableWrap").innerHTML = ordersCache.length
    ? `<table>
        <thead><tr><th>Código</th><th>Cliente</th><th>Itens</th><th>Total</th><th>Pagamento</th><th>Status Entrega</th><th>Ação</th></tr></thead>
        <tbody>
          ${ordersCache
            .map(
              (o) => `
            <tr>
              <td><strong>${esc(o.order_code)}</strong><div style="font-size:0.72rem; color:var(--ink-muted);">${esc(o.created_at)}</div></td>
              <td>${esc(o.customer_name)}<div style="font-size:0.72rem; color:var(--ink-muted);">${esc(o.shipping_city)}/${esc(o.shipping_state)}</div></td>
              <td>${(o.items || []).reduce((a, i) => a + i.quantity, 0)} un.</td>
              <td><strong>${fmtBRL(o.total)}</strong><div style="font-size:0.72rem; color:var(--ink-muted);">${o.payment_method.toUpperCase()}</div></td>
              <td>${statusPill(o.payment_status)}</td>
              <td>${statusPill(o.order_status)}</td>
              <td><button class="btn btn-soft btn-sm" onclick="openOrderModal(${o.id})">Gerenciar</button></td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>`
    : `<p style="color:var(--ink-muted); text-align:center; padding:24px;">Nenhum pedido com este filtro.</p>`;
}

function openOrderModal(orderId) {
  const o = ordersCache.find((x) => x.id === orderId);
  if (!o) return;
  const cleanPhone = String(o.customer_phone || "").replace(/\D/g, "");
  const phoneBR = cleanPhone.startsWith("55") ? cleanPhone : `55${cleanPhone}`;
  const waMsg = encodeURIComponent(
    `Olá ${o.customer_name}! Aqui é da A&M Cosméticos. Seu pedido ${o.order_code} está com status: ${o.order_status.toUpperCase()}.${o.tracking_code ? " Código de rastreio: " + o.tracking_code : ""}`
  );

  document.getElementById("orderModalContent").innerHTML = `
    <div class="card-header">
      <h3>Pedido ${esc(o.order_code)}</h3>
      <button class="btn btn-outline btn-sm" onclick="closeAdminModal('orderModalBackdrop')">Fechar ×</button>
    </div>
    <div class="grid-2" style="background:var(--bg); padding:14px; border-radius:14px; margin-bottom:16px; font-size:0.83rem;">
      <div>
        <strong>Cliente:</strong> ${esc(o.customer_name)}<br/>
        <strong>E-mail:</strong> ${esc(o.customer_email)}<br/>
        <strong>WhatsApp:</strong> ${esc(o.customer_phone)}
      </div>
      <div>
        <strong>Endereço:</strong> ${esc(o.shipping_address)}, ${esc(o.shipping_number)} ${esc(o.shipping_complement)}<br/>
        ${esc(o.shipping_neighborhood)} — ${esc(o.shipping_city)}/${esc(o.shipping_state)} • CEP ${esc(o.shipping_cep)}<br/>
        <strong>Frete:</strong> ${esc(o.shipping_method)} (${fmtBRL(o.shipping_cost)})
      </div>
    </div>

    <div style="margin-bottom:16px;">
      <strong style="font-size:0.84rem;">Itens Comprados:</strong>
      ${(o.items || [])
        .map(
          (it) => `
        <div style="display:flex; justify-content:space-between; padding:7px 0; border-bottom:1px solid #F4EAE7; font-size:0.84rem;">
          <span>${it.quantity}x ${esc(it.product_name)}</span>
          <strong>${fmtBRL(it.subtotal)}</strong>
        </div>`
        )
        .join("")}
      <div style="display:flex; justify-content:space-between; padding-top:8px; font-size:0.95rem;">
        <strong>Total do Pedido (${o.payment_method.toUpperCase()})</strong>
        <strong>${fmtBRL(o.total)}</strong>
      </div>
    </div>

    <form onsubmit="updateOrder(event, ${o.id})">
      <div class="grid-2">
        <div class="field">
          <label>Status do Pagamento</label>
          <select id="omPayStatus">
            <option value="pending" ${o.payment_status === "pending" ? "selected" : ""}>Aguardando Pagamento</option>
            <option value="approved" ${o.payment_status === "approved" ? "selected" : ""}>Pagamento Aprovado</option>
            <option value="rejected" ${o.payment_status === "rejected" ? "selected" : ""}>Recusado / Estornado</option>
          </select>
        </div>
        <div class="field">
          <label>Status da Entrega</label>
          <select id="omOrderStatus">
            <option value="recebido" ${o.order_status === "recebido" ? "selected" : ""}>Pedido Recebido</option>
            <option value="preparando" ${o.order_status === "preparando" ? "selected" : ""}>Em Preparação</option>
            <option value="enviado" ${o.order_status === "enviado" ? "selected" : ""}>Enviado</option>
            <option value="entregue" ${o.order_status === "entregue" ? "selected" : ""}>Entregue</option>
            <option value="cancelado" ${o.order_status === "cancelado" ? "selected" : ""}>Cancelado</option>
          </select>
        </div>
      </div>
      <div class="field"><label>Código de Rastreio (Correios / Transportadora)</label><input type="text" id="omTracking" value="${esc(o.tracking_code)}" placeholder="Ex.: BR123456789SP" /></div>
      <div class="field"><label>Observações Internas / Bilhete</label><textarea id="omNotes" rows="2">${esc(o.notes)}</textarea></div>
      <div style="display:flex; justify-content:space-between; gap:10px; flex-wrap:wrap; margin-top:12px;">
        <a href="https://wa.me/${phoneBR}?text=${waMsg}" target="_blank" rel="noopener" class="btn btn-outline">Avisar Cliente no WhatsApp ↗</a>
        <button type="submit" class="btn btn-primary">Salvar Atualização do Pedido</button>
      </div>
    </form>`;

  document.getElementById("orderModalBackdrop").classList.add("open");
}

async function updateOrder(e, orderId) {
  e.preventDefault();
  const res = await apiFetch(`/api/admin/orders/${orderId}`, {
    method: "PATCH",
    body: JSON.stringify({
      payment_status: document.getElementById("omPayStatus").value,
      order_status: document.getElementById("omOrderStatus").value,
      tracking_code: document.getElementById("omTracking").value,
      notes: document.getElementById("omNotes").value,
    }),
  });
  if (!res.ok) return showToast("Erro ao atualizar pedido.");
  closeAdminModal("orderModalBackdrop");
  showToast("Pedido atualizado!");
  loadOrders();
}

/* ---------- Coupons ---------- */
async function loadCoupons() {
  const res = await apiFetch("/api/admin/coupons");
  const data = await res.json();
  document.getElementById("couponsTableWrap").innerHTML = `
    <table>
      <thead><tr><th>Código</th><th>Desconto</th><th>Mínimo</th><th>Usos</th><th>Status</th><th>Ações</th></tr></thead>
      <tbody>
        ${(data.coupons || [])
          .map(
            (c) => `
          <tr>
            <td><strong>${esc(c.code)}</strong><div style="font-size:0.74rem; color:var(--ink-muted);">${esc(c.description)}</div></td>
            <td>${c.discount_type === "percent" ? `${c.discount_value}%` : fmtBRL(c.discount_value)}</td>
            <td>${fmtBRL(c.min_order)}</td>
            <td>${c.uses_count}${c.max_uses ? ` / ${c.max_uses}` : ""}</td>
            <td>${c.active ? `<span class="pill pill-green">Ativo</span>` : `<span class="pill pill-red">Pausado</span>`}</td>
            <td style="white-space:nowrap;">
              <button class="btn btn-soft btn-sm" onclick="toggleCoupon(${c.id}, ${c.active ? 0 : 1})">${c.active ? "Pausar" : "Ativar"}</button>
              <button class="btn btn-danger btn-sm" onclick="deleteCoupon(${c.id})">Excluir</button>
            </td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

async function createCoupon(e) {
  e.preventDefault();
  const res = await apiFetch("/api/admin/coupons", {
    method: "POST",
    body: JSON.stringify({
      code: document.getElementById("cpCode").value,
      description: document.getElementById("cpDesc").value,
      discount_type: document.getElementById("cpType").value,
      discount_value: Number(document.getElementById("cpVal").value),
      min_order: Number(document.getElementById("cpMin").value || 0),
      max_uses: Number(document.getElementById("cpMax").value || 0),
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao criar cupom.");
  showToast(`Cupom ${data.coupon.code} criado!`);
  e.target.reset();
  loadCoupons();
}

async function toggleCoupon(id, active) {
  await apiFetch(`/api/admin/coupons/${id}`, { method: "PATCH", body: JSON.stringify({ active: Boolean(active) }) });
  loadCoupons();
}

async function deleteCoupon(id) {
  if (!confirm("Excluir este cupom?")) return;
  await apiFetch(`/api/admin/coupons/${id}`, { method: "DELETE" });
  loadCoupons();
}

/* ---------- Flash Sales (Relâmpago da Meia-Noite) ---------- */
function toggleFlashModeFields() {
  const mode = document.getElementById("fsMode").value;
  document.getElementById("fsDailyFields").classList.toggle("hidden", mode !== "daily_midnight");
  document.getElementById("fsScheduledFields").classList.toggle("hidden", mode !== "scheduled");
}

function toggleFlashScopeFields() {
  const scope = document.getElementById("fsScope").value;
  document.getElementById("fsCategoryBox").classList.toggle("hidden", scope !== "category");
  document.getElementById("fsProductsBox").classList.toggle("hidden", scope !== "products");
}

function fillNextMidnight() {
  const now = new Date();
  const next = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0);
  const end = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 6, 0);
  const toLocal = (d) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}T${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  document.getElementById("fsStartAt").value = toLocal(next);
  document.getElementById("fsEndAt").value = toLocal(end);
}

function formatDurationCompact(secs) {
  const h = Math.floor(secs / 3600);
  const m = Math.floor((secs % 3600) / 60);
  return `${h}h ${String(m).padStart(2, "0")}m`;
}

async function loadFlashSales() {
  const [fsRes, prRes] = await Promise.all([apiFetch("/api/admin/flash-sales"), apiFetch("/api/admin/products")]);
  const data = await fsRes.json();
  const pData = await prRes.json();
  productsCache = pData.products || [];
  flashSalesCache = data.flash_sales || [];

  document.getElementById("flashBrClock").textContent = `Horário de Brasília: ${data.server_clock_br || "--:--"}`;
  document.getElementById("fsProductsCheckboxes").innerHTML = productsCache
    .map((p) => `<label><input type="checkbox" class="fs-prod-chk" value="${p.id}" /> ${esc(p.name)} (${fmtBRL(p.price)})</label>`)
    .join("");

  document.getElementById("flashTableWrap").innerHTML = flashSalesCache.length
    ? `<table>
        <thead><tr><th>Campanha</th><th>Desconto</th><th>Programação</th><th>Status</th><th>Ações</th></tr></thead>
        <tbody>
          ${flashSalesCache
            .map((s) => {
              let badge = `<span class="pill pill-red">Pausado</span>`;
              if (s.state === "active") badge = `<span class="pill pill-green">⚡ NO AR (${formatDurationCompact(s.seconds_remaining)})</span>`;
              else if (s.state === "upcoming") badge = `<span class="pill pill-amber">🌙 Em ${formatDurationCompact(s.seconds_until_start)}</span>`;
              else if (s.state === "ended") badge = `<span class="pill pill-red">Encerrado</span>`;

              const schedDesc =
                s.schedule_mode === "daily_midnight"
                  ? `Todo dia ${esc(s.daily_start_time)} → ${esc(s.daily_end_time)}`
                  : `${esc(s.start_at)} → ${esc(s.end_at)}`;

              return `
              <tr>
                <td><strong>${esc(s.name)}</strong><div style="font-size:0.73rem; color:var(--ink-muted);">${esc(s.scope_label)}</div></td>
                <td><strong style="color:var(--rose-dark);">${Math.round(s.discount_percent)}% OFF</strong></td>
                <td style="font-size:0.79rem;">${schedDesc}</td>
                <td>${badge}</td>
                <td style="white-space:nowrap;">
                  <button class="btn btn-soft btn-sm" onclick="editFlashSale(${s.id})">Editar</button>
                  <button class="btn btn-outline btn-sm" onclick="testFlashNow(${s.id})" title="Ativa por 1 hora para testar agora na loja">Testar Agora</button>
                  <button class="btn btn-outline btn-sm" onclick="toggleFlashActive(${s.id}, ${s.active ? 0 : 1})">${s.active ? "Pausar" : "Ativar"}</button>
                  <button class="btn btn-danger btn-sm" onclick="deleteFlashSale(${s.id})">Excluir</button>
                </td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>`
    : `<p style="color:var(--ink-muted); text-align:center; padding:24px;">Nenhuma campanha relâmpago cadastrada ainda.</p>`;
}

function resetFlashForm() {
  document.getElementById("fsId").value = "";
  document.getElementById("flashFormTitle").textContent = "Programar Novo Relâmpago";
  document.getElementById("btnCancelFlashEdit").classList.add("hidden");
  document.getElementById("flashForm").reset();
  document.getElementById("fsMode").value = "daily_midnight";
  document.getElementById("fsDailyStart").value = "00:00";
  document.getElementById("fsDailyEnd").value = "06:00";
  document.getElementById("fsScope").value = "all";
  document.getElementById("fsActive").checked = true;
  document.getElementById("fsCountdown").checked = true;
  document.querySelectorAll(".fs-prod-chk").forEach((c) => (c.checked = false));
  toggleFlashModeFields();
  toggleFlashScopeFields();
}

function editFlashSale(id) {
  const s = flashSalesCache.find((x) => x.id === id);
  if (!s) return;
  document.getElementById("fsId").value = s.id;
  document.getElementById("flashFormTitle").textContent = "Editar Programação Relâmpago";
  document.getElementById("btnCancelFlashEdit").classList.remove("hidden");
  document.getElementById("fsName").value = s.name;
  document.getElementById("fsDiscount").value = s.discount_percent;
  document.getElementById("fsMode").value = s.schedule_mode;
  document.getElementById("fsDailyStart").value = s.daily_start_time || "00:00";
  document.getElementById("fsDailyEnd").value = s.daily_end_time || "06:00";
  document.getElementById("fsStartAt").value = (s.start_at || "").replace(" ", "T").slice(0, 16);
  document.getElementById("fsEndAt").value = (s.end_at || "").replace(" ", "T").slice(0, 16);
  document.getElementById("fsScope").value = s.apply_scope || "all";
  document.getElementById("fsCategory").value = s.target_category || "Body Splash";
  document.getElementById("fsActive").checked = Boolean(s.active);
  document.getElementById("fsCountdown").checked = Boolean(s.show_countdown_before);
  const selectedIds = new Set(String(s.target_product_ids || "").split(",").map((x) => x.trim()));
  document.querySelectorAll(".fs-prod-chk").forEach((c) => (c.checked = selectedIds.has(c.value)));
  toggleFlashModeFields();
  toggleFlashScopeFields();
}

async function saveFlashSale(e) {
  e.preventDefault();
  const id = document.getElementById("fsId").value;
  const prodIds = Array.from(document.querySelectorAll(".fs-prod-chk:checked")).map((c) => c.value);
  const payload = {
    name: document.getElementById("fsName").value.trim(),
    discount_percent: Number(document.getElementById("fsDiscount").value),
    schedule_mode: document.getElementById("fsMode").value,
    daily_start_time: document.getElementById("fsDailyStart").value || "00:00",
    daily_end_time: document.getElementById("fsDailyEnd").value || "06:00",
    start_at: document.getElementById("fsStartAt").value,
    end_at: document.getElementById("fsEndAt").value,
    apply_scope: document.getElementById("fsScope").value,
    target_category: document.getElementById("fsCategory").value,
    target_product_ids: prodIds,
    active: document.getElementById("fsActive").checked,
    show_countdown_before: document.getElementById("fsCountdown").checked,
  };

  const res = await apiFetch(id ? `/api/admin/flash-sales/${id}` : "/api/admin/flash-sales", {
    method: id ? "PUT" : "POST",
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao salvar programação.");
  showToast("Programação Relâmpago salva!");
  resetFlashForm();
  loadFlashSales();
}

async function testFlashNow(id) {
  if (!confirm("Ativar este desconto relâmpago AGORA por 1 hora para você testar na loja?")) return;
  const res = await apiFetch(`/api/admin/flash-sales/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ activate_now_test: true }),
  });
  if (!res.ok) return showToast("Erro ao ativar teste.");
  showToast("⚡ Relâmpago ativado agora! Abra a loja para ver os preços com desconto!");
  loadFlashSales();
}

async function toggleFlashActive(id, active) {
  await apiFetch(`/api/admin/flash-sales/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ active: Boolean(active) }),
  });
  loadFlashSales();
}

async function deleteFlashSale(id) {
  if (!confirm("Excluir esta programação relâmpago?")) return;
  await apiFetch(`/api/admin/flash-sales/${id}`, { method: "DELETE" });
  showToast("Programação removida.");
  loadFlashSales();
}

/* ---------- Marketing (Reviews & Newsletter) ---------- */
async function loadMarketing() {
  const [revRes, nlRes] = await Promise.all([apiFetch("/api/admin/reviews"), apiFetch("/api/admin/newsletter")]);
  const revData = await revRes.json();
  const nlData = await nlRes.json();

  document.getElementById("reviewsTableWrap").innerHTML = `
    <table>
      <thead><tr><th>Cliente</th><th>Produto</th><th>Nota</th><th>Comentário</th><th>Ação</th></tr></thead>
      <tbody>
        ${(revData.reviews || [])
          .map(
            (r) => `
          <tr>
            <td><strong>${esc(r.customer_name)}</strong></td>
            <td>${esc(r.product_name)}</td>
            <td style="color:#CFA052;">${"★".repeat(r.rating)}</td>
            <td>${esc(r.comment)}</td>
            <td style="white-space:nowrap;">
              <button class="btn btn-soft btn-sm" onclick="toggleReview(${r.id}, ${r.approved ? 0 : 1})">${r.approved ? "Ocultar" : "Aprovar"}</button>
              <button class="btn btn-danger btn-sm" onclick="deleteReview(${r.id})">Excluir</button>
            </td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;

  document.getElementById("newsletterTableWrap").innerHTML = `
    <table>
      <thead><tr><th>Nome</th><th>E-mail</th><th>WhatsApp</th><th>Cadastro</th></tr></thead>
      <tbody>
        ${(nlData.subscribers || [])
          .map(
            (s) => `
          <tr>
            <td><strong>${esc(s.name || "—")}</strong></td>
            <td>${esc(s.email)}</td>
            <td>${esc(s.whatsapp || "—")}</td>
            <td>${esc(s.created_at)}</td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

async function toggleReview(id, approved) {
  await apiFetch(`/api/admin/reviews/${id}`, { method: "PATCH", body: JSON.stringify({ approved: Boolean(approved) }) });
  loadMarketing();
}
async function deleteReview(id) {
  if (!confirm("Remover esta avaliação?")) return;
  await apiFetch(`/api/admin/reviews/${id}`, { method: "DELETE" });
  loadMarketing();
}
function exportNewsletter() {
  window.open(`/api/admin/newsletter/export?token=${encodeURIComponent(authToken)}`, "_blank");
}

/* ---------- Users & Permissions (ADM) ---------- */
async function loadUsers() {
  if (currentUser) {
    document.getElementById("mpName").value = currentUser.name || "";
    document.getElementById("mpUsername").value = currentUser.email || "";
    document.getElementById("mpCurPw").value = "";
    document.getElementById("mpNewPw").value = "";
  }
  const isAdmin = currentUser && (currentUser.role === "admin" || currentUser.is_admin);
  if (!isAdmin) return;

  const res = await apiFetch("/api/admin/users");
  const data = await res.json();
  usersCache = data.users || [];

  document.getElementById("usersTableWrap").innerHTML = `
    <table>
      <thead><tr><th>Nome</th><th>Usuário / Login</th><th>Permissão</th><th>Ações</th></tr></thead>
      <tbody>
        ${usersCache
          .map(
            (u) => `
          <tr>
            <td><strong>${esc(u.name)}</strong>${u.id === currentUser.id ? ` <span class="pill pill-rose">Você</span>` : ""}</td>
            <td>${esc(u.email)}</td>
            <td>${u.is_admin ? `<span class="pill pill-green">ADM (Total)</span>` : `<span class="pill pill-amber">Não ADM (Operador)</span>`}</td>
            <td style="white-space:nowrap;">
              <button class="btn btn-soft btn-sm" onclick="openEditUserModal(${u.id})">Editar</button>
              ${u.id !== currentUser.id ? `<button class="btn btn-danger btn-sm" onclick="deleteUser(${u.id})">Excluir</button>` : ""}
            </td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

async function saveMyProfile(e) {
  e.preventDefault();
  const res = await apiFetch("/api/admin/profile", {
    method: "PUT",
    body: JSON.stringify({
      name: document.getElementById("mpName").value.trim(),
      username: document.getElementById("mpUsername").value.trim(),
      current_password: document.getElementById("mpCurPw").value,
      new_password: document.getElementById("mpNewPw").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao atualizar usuário.");
  currentUser = data.user;
  showToast(data.message);
  enterPanel(currentUser);
  loadUsers();
}

async function createUser(e) {
  e.preventDefault();
  const res = await apiFetch("/api/admin/users", {
    method: "POST",
    body: JSON.stringify({
      name: document.getElementById("nuName").value.trim(),
      username: document.getElementById("nuUsername").value.trim(),
      password: document.getElementById("nuPassword").value,
      is_admin: document.getElementById("nuRole").value === "admin",
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao cadastrar usuário.");
  showToast(`Usuário ${data.user.email} criado!`);
  e.target.reset();
  loadUsers();
}

function openEditUserModal(userId) {
  const u = usersCache.find((x) => x.id === userId);
  if (!u) return;
  document.getElementById("euId").value = u.id;
  document.getElementById("euName").value = u.name;
  document.getElementById("euUsername").value = u.email;
  document.getElementById("euPassword").value = "";
  document.getElementById("euRole").value = u.is_admin ? "admin" : "operador";
  document.getElementById("userModalBackdrop").classList.add("open");
}

async function saveEditedUser(e) {
  e.preventDefault();
  const id = document.getElementById("euId").value;
  const res = await apiFetch(`/api/admin/users/${id}`, {
    method: "PUT",
    body: JSON.stringify({
      name: document.getElementById("euName").value.trim(),
      username: document.getElementById("euUsername").value.trim(),
      password: document.getElementById("euPassword").value,
      is_admin: document.getElementById("euRole").value === "admin",
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao atualizar usuário.");
  closeAdminModal("userModalBackdrop");
  if (currentUser && Number(id) === currentUser.id) {
    currentUser = data.user;
    enterPanel(currentUser);
  }
  showToast("Usuário atualizado com sucesso!");
  loadUsers();
}

async function deleteUser(id) {
  if (!confirm("Deseja realmente excluir este usuário?")) return;
  const res = await apiFetch(`/api/admin/users/${id}`, { method: "DELETE" });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao excluir usuário.");
  showToast("Usuário excluído.");
  loadUsers();
}

/* ---------- Settings ---------- */
async function loadSettings() {
  const res = await apiFetch("/api/admin/settings");
  const data = await res.json();
  storeSettings = data.settings || {};

  const map = {
    stStoreName: "store_name",
    stWhatsapp: "whatsapp",
    stInstagram: "instagram",
    stEmail: "email",
    stAnnouncement: "announcement_bar",
    stFreeShip: "free_shipping_threshold",
    stPixPct: "pix_discount_percent",
    stMaxInst: "max_installments",
    stOriginCep: "origin_cep",
    stLocalCity: "local_delivery_city",
    stLocalFee: "local_delivery_fee",
    stMpMode: "mp_mode",
    stMpToken: "mp_access_token",
    stMpPublic: "mp_public_key",
    stPixKey: "pix_key_fallback",
    stPixName: "pix_merchant_name",
    stPixCity: "pix_merchant_city",
  };
  Object.entries(map).forEach(([elId, key]) => {
    const el = document.getElementById(elId);
    if (el) el.value = storeSettings[key] ?? "";
  });
}

async function saveSettings(e) {
  e.preventDefault();
  const payload = {
    store_name: document.getElementById("stStoreName").value,
    whatsapp: document.getElementById("stWhatsapp").value,
    instagram: document.getElementById("stInstagram").value,
    email: document.getElementById("stEmail").value,
    announcement_bar: document.getElementById("stAnnouncement").value,
    free_shipping_threshold: document.getElementById("stFreeShip").value,
    pix_discount_percent: document.getElementById("stPixPct").value,
    max_installments: document.getElementById("stMaxInst").value,
    origin_cep: document.getElementById("stOriginCep").value,
    local_delivery_city: document.getElementById("stLocalCity").value,
    local_delivery_fee: document.getElementById("stLocalFee").value,
    mp_mode: document.getElementById("stMpMode").value,
    mp_access_token: document.getElementById("stMpToken").value,
    mp_public_key: document.getElementById("stMpPublic").value,
    pix_key_fallback: document.getElementById("stPixKey").value,
    pix_merchant_name: document.getElementById("stPixName").value,
    pix_merchant_city: document.getElementById("stPixCity").value,
  };
  const res = await apiFetch("/api/admin/settings", { method: "PUT", body: JSON.stringify(payload) });
  if (!res.ok) return showToast("Erro ao salvar configurações.");
  showToast("Configurações da A&M Cosméticos salvas!");
}

async function changePassword(e) {
  e.preventDefault();
  const res = await apiFetch("/api/admin/change-password", {
    method: "POST",
    body: JSON.stringify({
      current_password: document.getElementById("pwCur").value,
      new_password: document.getElementById("pwNew").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao alterar senha.");
  showToast(data.message);
  e.target.reset();
}

function closeAdminModal(id) {
  document.getElementById(id).classList.remove("open");
}

checkSession();
