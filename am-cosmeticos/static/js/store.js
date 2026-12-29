/* ==========================================================================
   A&M COSMÉTICOS — Storefront Controller (Cart, Quiz, ViaCEP, Mercado Pago)
   ========================================================================== */

const state = {
  settings: {
    store_name: "A&M Cosméticos",
    whatsapp: "5511999999999",
    free_shipping_threshold: 149.9,
    pix_discount_percent: 5,
    max_installments: 3,
    mp_mode: "demo",
  },
  allProducts: [],
  filteredProducts: [],
  flashSale: null,
  flashTimer: null,
  cart: JSON.parse(localStorage.getItem("am_cart") || "[]"),
  wishlist: JSON.parse(localStorage.getItem("am_wishlist") || "[]"),
  coupon: null,
  filters: {
    q: "",
    category: "Todos",
    family: "Todas",
    maxPrice: "",
    sort: "bestsellers",
  },
  checkout: {
    step: 1,
    customer: { name: "", email: "", phone: "", cpf: "" },
    address: { cep: "", address: "", number: "", complement: "", neighborhood: "", city: "", state: "" },
    shippingOptions: [],
    selectedShipping: null,
    paymentMethod: "pix",
    installments: 1,
    notes: "",
    createdOrder: null,
  },
  quiz: { step: 0, answers: {} },
};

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
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.remove("show"), 3200);
}

/* ---------- Bootstrap & API ---------- */
async function initStore() {
  try {
    const [bootRes, prodRes] = await Promise.all([
      fetch("/api/store/bootstrap").then((r) => r.json()),
      fetch("/api/products").then((r) => r.json()),
    ]);

    if (bootRes.settings) {
      state.settings = { ...state.settings, ...bootRes.settings };
      applyStoreSettings();
    }
    if (bootRes.banners && bootRes.banners.length) {
      const b = bootRes.banners[0];
      document.getElementById("heroBadge").textContent = "✦ " + b.badge_text;
      document.getElementById("heroSubtitle").textContent = b.subtitle;
      if (b.image_url) document.getElementById("heroImage").src = b.image_url;
    }
    renderFeaturedReviews(bootRes.featured_reviews || []);
    state.allProducts = prodRes.products || [];
    state.filteredProducts = [...state.allProducts];
    syncCartPricesFromCatalog();
    renderFlashSaleBanner(bootRes.flash_sale || null);
    renderProducts();
    updateBadges();
    bindControls();

    // Check URL return from Mercado Pago Checkout Pro
    const params = new URLSearchParams(window.location.search);
    if (params.get("pedido")) {
      openTrackModal(params.get("pedido"));
    }
  } catch (err) {
    console.error(err);
    showToast("Não foi possível carregar o catálogo. Recarregue a página.");
  }
}

function syncCartPricesFromCatalog() {
  if (!state.cart.length || !state.allProducts.length) return;
  let updated = false;
  state.cart.forEach((item) => {
    const p = state.allProducts.find((x) => x.id === item.product_id);
    if (p && p.price !== item.price) {
      item.price = p.price;
      updated = true;
    }
  });
  if (updated) saveCart();
}

function renderFlashSaleBanner(sale) {
  const sec = document.getElementById("flashSaleSection");
  const banner = document.getElementById("flashBanner");
  clearInterval(state.flashTimer);
  state.flashSale = sale;

  if (!sale || (sale.state !== "active" && sale.state !== "upcoming")) {
    sec.style.display = "none";
    return;
  }

  sec.style.display = "block";
  const isLive = sale.state === "active";
  banner.classList.toggle("live", isLive);

  const pct = Math.round(sale.discount_percent || 0);
  const scope = sale.scope_label || "Toda a Loja";

  if (isLive) {
    document.getElementById("flashKicker").textContent = "⚡ Relâmpago no Ar Agora";
    document.getElementById("flashTitle").textContent = `${sale.name} — ${pct}% OFF aplicado!`;
    document.getElementById("flashSubtitle").textContent = `Desconto automático em ${scope}. Aproveite antes do relógio zerar!`;
    document.getElementById("flashCta").textContent = "Aproveitar Agora";
  } else {
    document.getElementById("flashKicker").textContent = "🌙 Programado para a Meia-Noite";
    document.getElementById("flashTitle").textContent = `${sale.name} — ${pct}% OFF em breve`;
    document.getElementById("flashSubtitle").textContent = `Válido em ${scope}. O desconto entra automaticamente quando o cronômetro zerar (Horário de Brasília).`;
    document.getElementById("flashCta").textContent = "Escolher Favoritos";
  }

  let secsLeft = isLive ? Number(sale.seconds_remaining || 0) : Number(sale.seconds_until_start || 0);
  const tick = () => {
    const h = Math.floor(secsLeft / 3600);
    const m = Math.floor((secsLeft % 3600) / 60);
    const s = Math.floor(secsLeft % 60);
    document.getElementById("cdHours").textContent = String(h).padStart(2, "0");
    document.getElementById("cdMins").textContent = String(m).padStart(2, "0");
    document.getElementById("cdSecs").textContent = String(s).padStart(2, "0");

    if (secsLeft <= 0) {
      clearInterval(state.flashTimer);
      setTimeout(refreshMidnightPricing, 1200);
      return;
    }
    secsLeft -= 1;
  };
  tick();
  state.flashTimer = setInterval(tick, 1000);
}

async function refreshMidnightPricing() {
  try {
    const [bootRes, prodRes] = await Promise.all([
      fetch("/api/store/bootstrap").then((r) => r.json()),
      fetch("/api/products").then((r) => r.json()),
    ]);
    state.allProducts = prodRes.products || [];
    syncCartPricesFromCatalog();
    renderFlashSaleBanner(bootRes.flash_sale || null);
    await fetchFilteredProducts();
    if (bootRes.flash_sale && bootRes.flash_sale.state === "active") {
      showToast("⚡ Relâmpago da Meia-Noite ativado! Descontos aplicados na loja!");
    }
  } catch (_) {}
}

function applyStoreSettings() {
  const s = state.settings;
  if (s.announcement_bar) document.getElementById("announcementBar").textContent = s.announcement_bar;
  document.getElementById("trustFreeShipping").textContent = `Em compras acima de ${fmtBRL(s.free_shipping_threshold)}`;
  document.getElementById("footerEmail").textContent = s.email || "contato@amcosmeticos.com.br";
  document.getElementById("footerInsta").textContent = s.instagram || "@amcosmeticos.oficial";
  const cleanPhone = String(s.whatsapp || "5511999999999").replace(/\D/g, "");
  document.getElementById("whatsappFloat").href =
    `https://wa.me/${cleanPhone}?text=${encodeURIComponent("Olá A&M Cosméticos! Gostaria de ajuda para escolher uma fragrância.")}`;
}

function bindControls() {
  document.querySelectorAll("#categoryPills .filter-pill").forEach((btn) => {
    btn.addEventListener("click", () => filterByCategory(btn.dataset.cat));
  });
  document.getElementById("familyFilter").addEventListener("change", (e) => {
    state.filters.family = e.target.value;
    fetchFilteredProducts();
  });
  document.getElementById("priceFilter").addEventListener("change", (e) => {
    state.filters.maxPrice = e.target.value;
    fetchFilteredProducts();
  });
  document.getElementById("sortFilter").addEventListener("change", (e) => {
    state.filters.sort = e.target.value;
    fetchFilteredProducts();
  });

  let searchTimer;
  const onSearchInput = (e) => {
    const val = e.target.value;
    const gs = document.getElementById("globalSearch");
    const ms = document.getElementById("mobileSearch");
    if (gs && gs !== e.target) gs.value = val;
    if (ms && ms !== e.target) ms.value = val;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.filters.q = val.trim();
      fetchFilteredProducts();
      if (state.filters.q.length > 1) {
        document.getElementById("catalogo").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }, 240);
  };
  document.getElementById("globalSearch").addEventListener("input", onSearchInput);
  document.getElementById("mobileSearch")?.addEventListener("input", onSearchInput);

  document.getElementById("newsletterForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/newsletter", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: document.getElementById("nlName").value,
        whatsapp: document.getElementById("nlWhats").value,
        email: document.getElementById("nlEmail").value,
      }),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.error || "Erro ao cadastrar.");
    showToast(data.message);
    e.target.reset();
  });
}

function filterByCategory(cat, scroll = false) {
  state.filters.category = cat;
  document.querySelectorAll("#categoryPills .filter-pill").forEach((b) => {
    b.classList.toggle("active", b.dataset.cat === cat);
  });
  fetchFilteredProducts();
  if (scroll) {
    document.getElementById("catalogo").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

async function fetchFilteredProducts() {
  const qs = new URLSearchParams();
  if (state.filters.q) qs.set("q", state.filters.q);
  if (state.filters.category && state.filters.category !== "Todos") qs.set("category", state.filters.category);
  if (state.filters.family && state.filters.family !== "Todas") qs.set("family", state.filters.family);
  if (state.filters.maxPrice) qs.set("max_price", state.filters.maxPrice);
  qs.set("sort", state.filters.sort);

  const res = await fetch(`/api/products?${qs.toString()}`);
  const data = await res.json();
  state.filteredProducts = data.products || [];
  renderProducts();
}

function renderProducts() {
  const grid = document.getElementById("productsGrid");
  const list = state.filteredProducts;
  document.getElementById("resultsCount").textContent = `${list.length} ${list.length === 1 ? "produto encontrado" : "produtos encontrados"}`;

  if (!list.length) {
    grid.innerHTML = `
      <div style="grid-column: 1 / -1; text-align:center; padding: 48px 20px; background: #fff; border-radius: 18px; border: 1px solid var(--border);">
        <h3 style="font-family: var(--font-serif); font-size: 1.6rem; margin-top:0;">Nenhuma fragrância encontrada com esses filtros</h3>
        <p style="color: var(--ink-muted);">Limpe os filtros ou faça nosso Quiz Olfativo para encontrar a combinação ideal.</p>
        <button class="btn btn-soft" onclick="resetFilters()">Ver Todos os Produtos</button>
      </div>`;
    return;
  }

  const pixMult = 1 - (state.settings.pix_discount_percent || 5) / 100;
  const maxInst = state.settings.max_installments || 3;

  grid.innerHTML = list
    .map((p) => {
      const wished = state.wishlist.includes(p.id);
      const pixPrice = p.price * pixMult;
      const instVal = p.price / maxInst;
      return `
      <article class="product-card">
        <div class="product-media" onclick="openProductDetail(${p.id})">
          <div class="product-badges">
            ${p.flash_sale_active ? `<span class="badge-pill badge-flash">${esc(p.flash_sale_badge)}</span>` : ""}
            ${p.badge ? `<span class="badge-pill">${esc(p.badge)}</span>` : ""}
            ${!p.flash_sale_active && p.discount_percent > 0 ? `<span class="badge-pill badge-discount">-${p.discount_percent}%</span>` : ""}
          </div>
          <button class="wish-btn ${wished ? "active" : ""}" onclick="event.stopPropagation(); toggleWish(${p.id})" title="Favoritar">
            ${wished ? "♥" : "♡"}
          </button>
          <img src="${esc(p.image_url)}" alt="${esc(p.name)}" loading="lazy" />
          <div class="quick-view-bar">Ver Pirâmide Olfativa &amp; Notas</div>
        </div>
        <div class="product-info">
          <div class="product-meta-top">
            <span class="family-tag">${esc(p.olfactory_family)} • ${esc(p.volume_ml)}</span>
            <span class="rating-mini">★ ${p.rating_avg.toFixed(1)}</span>
          </div>
          <h3 class="product-title" onclick="openProductDetail(${p.id})">${esc(p.name)}</h3>
          <p class="product-notes-preview">${esc(p.notes_top || p.description)}</p>
          <div class="product-pricing">
            ${p.compare_at_price > p.price ? `<span class="price-old">${fmtBRL(p.compare_at_price)}</span>` : ""}
            <span class="price-main">${fmtBRL(p.price)}</span>
            <span class="price-pix">${fmtBRL(pixPrice)} no Pix (${state.settings.pix_discount_percent}% OFF)</span>
            <span class="price-installment">ou ${maxInst}x de ${fmtBRL(instVal)} sem juros</span>
          </div>
          <button class="btn btn-primary btn-sm btn-block" onclick="addToCart(${p.id})" ${p.stock <= 0 ? "disabled" : ""}>
            ${p.stock > 0 ? "Adicionar à Sacola" : "Esgotado"}
          </button>
        </div>
      </article>`;
    })
    .join("");
}

function resetFilters() {
  state.filters = { q: "", category: "Todos", family: "Todas", maxPrice: "", sort: "bestsellers" };
  document.getElementById("globalSearch").value = "";
  const ms = document.getElementById("mobileSearch");
  if (ms) ms.value = "";
  document.getElementById("familyFilter").value = "Todas";
  document.getElementById("priceFilter").value = "";
  document.getElementById("sortFilter").value = "bestsellers";
  filterByCategory("Todos");
}

function renderFeaturedReviews(reviews) {
  const el = document.getElementById("featuredReviews");
  if (!reviews.length) return;
  el.innerHTML = reviews
    .slice(0, 6)
    .map(
      (r) => `
    <div class="review-card">
      <div class="stars">${"★".repeat(r.rating)}${"☆".repeat(5 - r.rating)}</div>
      <p>"${esc(r.comment)}"</p>
      <div class="review-author">
        <strong>${esc(r.customer_name)}</strong>
        <span>Compra verificada • ${esc(r.product_name)}</span>
      </div>
    </div>`
    )
    .join("");
}

/* ---------- Product Detail Modal ---------- */
async function openProductDetail(productId) {
  const res = await fetch(`/api/products/${productId}`);
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Produto não encontrado.");

  const p = data.product;
  const reviews = data.reviews || [];
  const related = data.related || [];
  const pixPrice = p.price * (1 - (state.settings.pix_discount_percent || 5) / 100);
  const maxInst = state.settings.max_installments || 3;

  document.getElementById("pmTitle").textContent = p.category;
  document.getElementById("productModalBody").innerHTML = `
    <div class="detail-grid">
      <div>
        <div class="detail-image-box">
          <img src="${esc(p.image_url)}" alt="${esc(p.name)}" />
        </div>
        ${p.inspired_reference ? `<div class="inspired-callout"><strong>Perfil Olfativo:</strong> ${esc(p.inspired_reference)}</div>` : ""}
      </div>
      <div>
        <div class="spec-pills" style="margin-top:0;">
          <span class="spec-pill">${esc(p.olfactory_family)}</span>
          <span class="spec-pill">Intensidade: ${esc(p.intensity)}</span>
          <span class="spec-pill">Fixação: ${esc(p.fixation_hours)}</span>
          <span class="spec-pill">${esc(p.volume_ml)}</span>
        </div>
        <h2 style="font-family:var(--font-serif); font-size:2rem; margin:6px 0 8px; line-height:1.12;">${esc(p.name)}</h2>
        <div style="font-size:0.84rem; color:var(--ink-muted); margin-bottom:14px;">
          <span style="color:#CFA052; font-weight:700;">★ ${p.rating_avg.toFixed(1)}</span> (${reviews.length} avaliações) •
          ${p.stock > 5 ? `<span style="color:var(--sage); font-weight:600;">Em estoque (${p.stock} un.)</span>` : `<span style="color:var(--danger); font-weight:600;">Últimas ${p.stock} unidades!</span>`}
        </div>

        <div style="margin-bottom: 14px;">
          ${p.compare_at_price > p.price ? `<span class="price-old" style="font-size:0.95rem;">${fmtBRL(p.compare_at_price)}</span>` : ""}
          <span class="price-main" style="font-size:1.7rem;">${fmtBRL(p.price)}</span>
          <span class="price-pix" style="font-size:0.88rem;">${fmtBRL(pixPrice)} no Pix (${state.settings.pix_discount_percent}% OFF)</span>
          <span class="price-installment" style="font-size:0.82rem;">ou até ${maxInst}x de ${fmtBRL(p.price / maxInst)} sem juros no cartão</span>
        </div>

        <p style="font-size:0.9rem; color:var(--ink-soft); margin:0 0 14px;">${esc(p.description)}</p>

        <div class="pyramid-box">
          <h4>✦ Pirâmide Olfativa</h4>
          <div class="pyramid-tier"><strong>Notas de Topo</strong><span>${esc(p.notes_top || "Acorde fresco inicial")}</span></div>
          <div class="pyramid-tier"><strong>Notas de Coração</strong><span>${esc(p.notes_heart || "Corpo floral envolvente")}</span></div>
          <div class="pyramid-tier"><strong>Notas de Fundo</strong><span>${esc(p.notes_base || "Base macia de longa duração")}</span></div>
        </div>

        <div style="display:flex; gap:10px; margin-bottom:16px;">
          <button class="btn btn-primary" style="flex:1;" onclick="addToCart(${p.id}); closeModal('productModal');">Adicionar à Sacola</button>
          <button class="btn btn-outline" onclick="toggleWish(${p.id})">${state.wishlist.includes(p.id) ? "♥ Salvo" : "♡ Favoritar"}</button>
        </div>

        <div style="background:var(--bg-ivory); border:1px solid var(--border); border-radius:12px; padding:12px;">
          <div style="font-size:0.78rem; font-weight:700; margin-bottom:6px;">Calcular frete e prazo</div>
          <div style="display:flex; gap:8px;">
            <input type="text" id="detailCep" placeholder="Digite seu CEP (ex.: 01310-100)" maxlength="9" style="flex:1; padding:8px 12px; border-radius:999px; border:1px solid var(--border-strong); font-size:0.82rem;" />
            <button class="btn btn-soft btn-sm" onclick="calcDetailShipping(${p.price})">Calcular</button>
          </div>
          <div id="detailShipRes" style="margin-top:8px; font-size:0.78rem; color:var(--ink-soft);"></div>
        </div>
      </div>
    </div>

    ${related.length ? `
      <div style="margin-top:28px; padding-top:22px; border-top:1px solid var(--border);">
        <h4 style="font-family:var(--font-serif); font-size:1.4rem; margin:0 0 14px;">Combine &amp; Potencialize a Fixação</h4>
        <div class="related-grid">
          ${related.map((r) => `
            <div style="border:1px solid var(--border); border-radius:14px; padding:12px; display:flex; align-items:center; gap:10px; background:var(--bg-ivory); min-width:0;">
              <img src="${esc(r.image_url)}" alt="${esc(r.name)}" style="width:58px; height:58px; border-radius:10px; object-fit:cover; cursor:pointer; flex-shrink:0;" onclick="openProductDetail(${r.id})" />
              <div style="flex:1; min-width:0;">
                <div style="font-size:0.8rem; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${esc(r.name)}</div>
                <div style="font-size:0.82rem; font-weight:700; color:var(--rose-dark);">${fmtBRL(r.price)}</div>
                <button class="btn btn-soft btn-sm" style="padding:4px 10px; font-size:0.72rem; margin-top:4px;" onclick="addToCart(${r.id})">+ Sacola</button>
              </div>
            </div>`).join("")}
        </div>
      </div>` : ""}

    <div style="margin-top:26px; padding-top:22px; border-top:1px solid var(--border);">
      <h4 style="font-family:var(--font-serif); font-size:1.4rem; margin:0 0 12px;">Avaliações (${reviews.length})</h4>
      <div style="display:grid; gap:10px; margin-bottom:16px;">
        ${reviews.length ? reviews.map((r) => `
          <div style="background:var(--bg-ivory); border-radius:12px; padding:12px 14px; border:1px solid var(--border);">
            <div style="display:flex; justify-content:space-between; font-size:0.8rem;">
              <strong>${esc(r.customer_name)}</strong>
              <span style="color:#CFA052;">${"★".repeat(r.rating)}</span>
            </div>
            <p style="margin:6px 0 0; font-size:0.84rem; color:var(--ink-soft);">${esc(r.comment)}</p>
          </div>`).join("") : `<p style="font-size:0.84rem; color:var(--ink-muted);">Seja a primeira a avaliar esta fragrância!</p>`}
      </div>
      <form onsubmit="submitReview(event, ${p.id})" class="review-form-grid">
        <input type="text" id="revName" placeholder="Seu nome" required style="padding:9px 14px; border-radius:10px; border:1px solid var(--border-strong); font-size:0.84rem;" />
        <select id="revRating" style="padding:9px 12px; border-radius:10px; border:1px solid var(--border-strong); font-size:0.84rem;">
          <option value="5">★★★★★ (5)</option>
          <option value="4">★★★★☆ (4)</option>
          <option value="3">★★★☆☆ (3)</option>
        </select>
        <input type="text" id="revComment" placeholder="Conte o que achou do cheiro e da fixação..." required class="review-comment-input" style="padding:9px 14px; border-radius:10px; border:1px solid var(--border-strong); font-size:0.84rem;" />
        <button type="submit" class="btn btn-outline btn-sm" style="width:fit-content;">Enviar Avaliação</button>
      </form>
    </div>`;

  openModal("productModal");
}

async function calcDetailShipping(price) {
  const cep = document.getElementById("detailCep").value;
  const out = document.getElementById("detailShipRes");
  out.textContent = "Calculando...";
  const res = await fetch("/api/shipping/calculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cep, subtotal: price }),
  });
  const data = await res.json();
  if (!res.ok) {
    out.innerHTML = `<span style="color:var(--danger);">${esc(data.error)}</span>`;
    return;
  }
  const loc = data.cep_info.city ? `${data.cep_info.city}/${data.cep_info.state}` : data.cep_info.cep;
  out.innerHTML = `<div style="margin-bottom:4px; font-weight:600;">Entrega para ${esc(loc)}:</div>` +
    data.options.map((o) => `<div>• <strong>${esc(o.name)}</strong>: ${o.price === 0 ? "Grátis" : fmtBRL(o.price)} (${esc(o.days)})</div>`).join("");
}

async function submitReview(e, productId) {
  e.preventDefault();
  const res = await fetch(`/api/products/${productId}/reviews`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      customer_name: document.getElementById("revName").value,
      rating: Number(document.getElementById("revRating").value),
      comment: document.getElementById("revComment").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao enviar avaliação.");
  showToast(data.message);
  openProductDetail(productId);
}

/* ---------- Wishlist ---------- */
function toggleWish(productId) {
  const idx = state.wishlist.indexOf(productId);
  if (idx >= 0) {
    state.wishlist.splice(idx, 1);
    showToast("Removido dos favoritos.");
  } else {
    state.wishlist.push(productId);
    showToast("Salvo nos seus favoritos ♥");
  }
  localStorage.setItem("am_wishlist", JSON.stringify(state.wishlist));
  updateBadges();
  renderProducts();
}

function openWishlistModal() {
  const items = state.allProducts.filter((p) => state.wishlist.includes(p.id));
  const body = document.getElementById("wishlistBody");
  if (!items.length) {
    body.innerHTML = `<p style="text-align:center; color:var(--ink-muted); padding:24px 0;">Você ainda não favoritou nenhuma fragrância. Clique no coração ♡ nos produtos que amar!</p>`;
  } else {
    body.innerHTML = items.map((p) => `
      <div class="cart-item">
        <img src="${esc(p.image_url)}" alt="${esc(p.name)}" />
        <div>
          <div class="cart-item-title">${esc(p.name)}</div>
          <div style="font-size:0.85rem; font-weight:700; color:var(--rose-dark);">${fmtBRL(p.price)}</div>
          <div style="display:flex; gap:8px; margin-top:8px;">
            <button class="btn btn-primary btn-sm" onclick="addToCart(${p.id}); closeModal('wishlistModal');">Adicionar à Sacola</button>
            <button class="remove-link" onclick="toggleWish(${p.id}); openWishlistModal();">Remover</button>
          </div>
        </div>
      </div>`).join("");
  }
  openModal("wishlistModal");
}

/* ---------- Cart Drawer ---------- */
function saveCart() {
  localStorage.setItem("am_cart", JSON.stringify(state.cart));
  updateBadges();
}

function updateBadges() {
  const totalQty = state.cart.reduce((acc, i) => acc + i.quantity, 0);
  document.getElementById("cartBadge").textContent = totalQty;
  const wb = document.getElementById("wishBadge");
  wb.textContent = state.wishlist.length;
  wb.classList.toggle("show", state.wishlist.length > 0);
}

function addToCart(productId, openDrawer = true) {
  const prod = state.allProducts.find((p) => p.id === productId);
  if (!prod) return;
  const existing = state.cart.find((i) => i.product_id === productId);
  if (existing) {
    if (existing.quantity >= prod.stock) return showToast("Limite do estoque atingido.");
    existing.quantity += 1;
  } else {
    state.cart.push({
      product_id: prod.id,
      name: prod.name,
      price: prod.price,
      image_url: prod.image_url,
      volume_ml: prod.volume_ml,
      quantity: 1,
    });
  }
  saveCart();
  showToast(`${prod.name} adicionado à sacola!`);
  if (openDrawer) openCart();
}

function changeCartQty(productId, delta) {
  const item = state.cart.find((i) => i.product_id === productId);
  if (!item) return;
  item.quantity += delta;
  if (item.quantity <= 0) {
    state.cart = state.cart.filter((i) => i.product_id !== productId);
  }
  saveCart();
  renderCart();
}

function getCartSubtotal() {
  return state.cart.reduce((acc, i) => acc + i.price * i.quantity, 0);
}

function openCart() {
  renderCart();
  document.getElementById("overlay").classList.add("open");
  document.getElementById("cartDrawer").classList.add("open");
}

function closeCart() {
  document.getElementById("cartDrawer").classList.remove("open");
  if (!document.querySelector(".modal.open")) {
    document.getElementById("overlay").classList.remove("open");
  }
}

function renderCart() {
  const subtotal = getCartSubtotal();
  const threshold = state.settings.free_shipping_threshold || 149.9;
  const missing = Math.max(0, threshold - subtotal);
  const pct = Math.min(100, (subtotal / threshold) * 100);

  document.getElementById("freeShippingBar").innerHTML = missing > 0
    ? `<div>Faltam <strong>${fmtBRL(missing)}</strong> para você ganhar <strong>Frete Grátis</strong> ✨</div>
       <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>`
    : `<div style="color:var(--sage); font-weight:700;">Parabéns! Você desbloqueou Frete Grátis A&amp;M ✨</div>
       <div class="progress-track"><div class="progress-fill" style="width:100%"></div></div>`;

  const listEl = document.getElementById("cartItems");
  const btnCheckout = document.getElementById("btnStartCheckout");

  if (!state.cart.length) {
    listEl.innerHTML = `
      <div style="text-align:center; padding: 48px 16px; color: var(--ink-muted);">
        <p style="font-family:var(--font-serif); font-size:1.5rem; color:var(--ink); margin-bottom:6px;">Sua sacola está vazia</p>
        <p style="font-size:0.85rem;">Explore nossos body splashes e perfumes para começar seu ritual.</p>
        <button class="btn btn-soft btn-sm" onclick="closeCart()">Explorar Fragrâncias</button>
      </div>`;
    document.getElementById("cartTotals").innerHTML = "";
    btnCheckout.disabled = true;
    return;
  }

  btnCheckout.disabled = false;
  const cartIds = new Set(state.cart.map((i) => i.product_id));
  const upsell = state.allProducts.find((p) => !cartIds.has(p.id) && p.stock > 0 && p.price <= 45);

  listEl.innerHTML =
    state.cart
      .map(
        (i) => `
      <div class="cart-item">
        <img src="${esc(i.image_url)}" alt="${esc(i.name)}" />
        <div>
          <div class="cart-item-title">${esc(i.name)}</div>
          <div style="font-size:0.75rem; color:var(--ink-muted);">${esc(i.volume_ml)} • ${fmtBRL(i.price)} cada</div>
          <div class="qty-row">
            <div class="qty-control">
              <button onclick="changeCartQty(${i.product_id}, -1)">−</button>
              <span>${i.quantity}</span>
              <button onclick="changeCartQty(${i.product_id}, 1)">+</button>
            </div>
            <strong>${fmtBRL(i.price * i.quantity)}</strong>
            <button class="remove-link" onclick="changeCartQty(${i.product_id}, -999)">Remover</button>
          </div>
        </div>
      </div>`
      )
      .join("") +
    (upsell && missing > 0
      ? `<div class="upsell-card">
           <img src="${esc(upsell.image_url)}" alt="${esc(upsell.name)}" />
           <div style="flex:1; min-width:0;">
             <div style="font-size:0.72rem; color:var(--rose-dark); font-weight:700;">COMPLETAR FRETE GRÁTIS</div>
             <div style="font-size:0.8rem; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${esc(upsell.name)}</div>
             <div style="font-size:0.8rem; font-weight:700;">${fmtBRL(upsell.price)}</div>
           </div>
           <button class="btn btn-soft btn-sm" onclick="addToCart(${upsell.id}, false); renderCart();">+ Add</button>
         </div>`
      : "");

  const discount = state.coupon ? state.coupon.discount : 0;
  const afterCoupon = Math.max(0, subtotal - discount);
  const pixPrice = afterCoupon * (1 - (state.settings.pix_discount_percent || 5) / 100);

  document.getElementById("cartTotals").innerHTML = `
    <div class="summary-line"><span>Subtotal</span><span>${fmtBRL(subtotal)}</span></div>
    ${discount > 0 ? `<div class="summary-line discount"><span>Cupom (${esc(state.coupon.code)})</span><span>− ${fmtBRL(discount)}</span></div>` : ""}
    <div class="summary-line total"><span>Total estimado</span><span>${fmtBRL(afterCoupon)}</span></div>
    <div style="text-align:right; font-size:0.77rem; color:var(--sage); font-weight:600;">ou ${fmtBRL(pixPrice)} no Pix (${state.settings.pix_discount_percent}% OFF)</div>`;
}

async function applyCartCoupon() {
  const code = document.getElementById("cartCouponInput").value.trim();
  const msg = document.getElementById("cartCouponMsg");
  if (!code) {
    state.coupon = null;
    msg.textContent = "";
    renderCart();
    return;
  }
  const res = await fetch("/api/coupons/validate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, subtotal: getCartSubtotal() }),
  });
  const data = await res.json();
  if (!res.ok) {
    state.coupon = null;
    msg.innerHTML = `<span style="color:var(--danger);">${esc(data.error)}</span>`;
    renderCart();
    return;
  }
  state.coupon = data;
  msg.innerHTML = `<span style="color:var(--sage); font-weight:600;">Cupom ${esc(data.code)} aplicado: −${fmtBRL(data.discount)}</span>`;
  renderCart();
}

/* ---------- Olfactory Quiz ---------- */
const QUIZ_STEPS = [
  {
    key: "vibe",
    title: "Qual sensação você mais ama sentir na pele?",
    options: [
      { value: "doce", title: "Doce & Aconchegante", desc: "Baunilha cremosa, chantilly, pralinê e calor." },
      { value: "floral", title: "Floral & Romântica", desc: "Pétalas de cerejeira, rosas suaves e feminilidade." },
      { value: "fresco", title: "Leve & Banho Tomado", desc: "Algodão, frutas frescas, brisa limpa e revigorante." },
      { value: "marcante", title: "Elegante & Marcante", desc: "Âmbar sofisticado, madeiras macias e presença." },
    ],
  },
  {
    key: "occasion",
    title: "Para qual momento você está procurando?",
    options: [
      { value: "dia", title: "Dia a dia & Trabalho", desc: "Versátil, agradável e perfeito para qualquer hora." },
      { value: "posbanho", title: "Pós-banho & Autocuidado", desc: "Aquele cheirinho delicioso para relaxar e brilhar." },
      { value: "noite", title: "Noite, Festas & Encontros", desc: "Para chamar atenção e receber muitos elogios." },
      { value: "presente", title: "Presentear Alguém Especial", desc: "Kits lindos prontos para encantar." },
    ],
  },
  {
    key: "intensity",
    title: "Qual intensidade de projeção você prefere?",
    options: [
      { value: "suave", title: "Suave & Delicada", desc: "Rente à pele, confortável e sutil." },
      { value: "moderada", title: "Moderada & Equilibrada", desc: "Todo mundo sente quando chega perto." },
      { value: "marcante", title: "Marcante & Duradoura", desc: "Deixa rastro elegante por muitas horas." },
      { value: "", title: "Gosto de variar!", desc: "Me surpreenda com as melhores opções." },
    ],
  },
  {
    key: "budget",
    title: "Qual faixa de valor você prefere hoje?",
    options: [
      { value: "ate40", title: "Até R$ 40,00", desc: "Body splashes incríveis e super acessíveis." },
      { value: "ate70", title: "Até R$ 70,00", desc: "Inclui nossos Eau de Parfum de alta fixação." },
      { value: "qualquer", title: "Quero ver kits também", desc: "Melhor custo-benefício em combos e presentes." },
    ],
  },
];

function openQuizModal() {
  state.quiz = { step: 0, answers: {} };
  renderQuizStep();
  openModal("quizModal");
}

function renderQuizStep() {
  const body = document.getElementById("quizModalBody");
  const stepObj = QUIZ_STEPS[state.quiz.step];
  body.innerHTML = `
    <div style="font-size:0.78rem; color:var(--rose-dark); font-weight:700; letter-spacing:0.08em; text-transform:uppercase;">
      Pergunta ${state.quiz.step + 1} de ${QUIZ_STEPS.length}
    </div>
    <h3 style="font-family:var(--font-serif); font-size:1.75rem; margin:6px 0 8px;">${stepObj.title}</h3>
    <div class="quiz-options">
      ${stepObj.options
        .map(
          (o) => `
        <button class="quiz-option" onclick="selectQuizOption('${stepObj.key}', '${o.value}')">
          <strong>${o.title}</strong>
          <span>${o.desc}</span>
        </button>`
        )
        .join("")}
    </div>`;
}

async function selectQuizOption(key, val) {
  state.quiz.answers[key] = val;
  if (state.quiz.step < QUIZ_STEPS.length - 1) {
    state.quiz.step += 1;
    renderQuizStep();
    return;
  }

  const body = document.getElementById("quizModalBody");
  body.innerHTML = `<p style="text-align:center; padding:32px;">Selecionando suas fragrâncias ideais...</p>`;
  const res = await fetch("/api/quiz/recommend", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(state.quiz.answers),
  });
  const data = await res.json();
  const recs = data.recommendations || [];

  body.innerHTML = `
    <div style="text-align:center; margin-bottom:18px;">
      <span class="eyebrow-pill" style="margin-bottom:8px;">✦ Resultado do Seu Perfil</span>
      <h3 style="font-family:var(--font-serif); font-size:1.8rem; margin:0;">Fragrâncias feitas para você</h3>
    </div>
    <div style="display:grid; gap:14px;">
      ${recs
        .map(
          (r) => `
        <div style="display:grid; grid-template-columns:92px 1fr; gap:14px; padding:14px; border:1px solid var(--border); border-radius:16px; background:var(--bg-ivory); align-items:center;">
          <img src="${esc(r.product.image_url)}" alt="${esc(r.product.name)}" style="width:92px; height:92px; border-radius:12px; object-fit:cover;" />
          <div>
            <span class="badge-pill" style="margin-bottom:4px;">${r.match_percent}% compatível com você</span>
            <div style="font-family:var(--font-serif); font-size:1.25rem; font-weight:600;">${esc(r.product.name)}</div>
            <div style="font-size:0.8rem; color:var(--ink-soft); margin:3px 0 8px;">${esc(r.reason)}</div>
            <div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
              <strong style="font-size:1rem;">${fmtBRL(r.product.price)}</strong>
              <div style="display:flex; gap:8px;">
                <button class="btn btn-outline btn-sm" onclick="closeModal('quizModal'); openProductDetail(${r.product.id});">Ver Notas</button>
                <button class="btn btn-primary btn-sm" onclick="addToCart(${r.product.id}); closeModal('quizModal');">+ Sacola</button>
              </div>
            </div>
          </div>
        </div>`
        )
        .join("")}
    </div>
    <div style="text-align:center; margin-top:16px;">
      <button class="btn btn-soft btn-sm" onclick="openQuizModal()">Refazer Quiz</button>
    </div>`;
}

/* ---------- Full Integrated Checkout (3 Steps) ---------- */
function openCheckout() {
  if (!state.cart.length) return showToast("Adicione produtos à sacola primeiro.");
  closeCart();
  state.checkout.step = 1;
  state.checkout.createdOrder = null;
  renderCheckout();
  openModal("checkoutModal");
}

function buildCheckoutSummaryHTML() {
  const subtotal = getCartSubtotal();
  const couponDisc = state.coupon ? state.coupon.discount : 0;
  const shipCost = state.checkout.selectedShipping ? state.checkout.selectedShipping.price : 0;
  const afterCoupon = Math.max(0, subtotal - couponDisc);
  const pixPct = state.settings.pix_discount_percent || 5;
  const pixDisc = state.checkout.paymentMethod === "pix" ? +(afterCoupon * (pixPct / 100)).toFixed(2) : 0;
  const total = Math.max(1, afterCoupon - pixDisc + shipCost);

  return `
    <div class="checkout-summary-box">
      <h4 style="font-family:var(--font-serif); font-size:1.3rem; margin:0 0 12px;">Resumo do Pedido</h4>
      <div style="display:grid; gap:8px; margin-bottom:14px; max-height:190px; overflow-y:auto;">
        ${state.cart.map((i) => `
          <div style="display:flex; justify-content:space-between; font-size:0.8rem; gap:8px;">
            <span>${i.quantity}x ${esc(i.name)}</span>
            <strong>${fmtBRL(i.price * i.quantity)}</strong>
          </div>`).join("")}
      </div>
      <div class="summary-line"><span>Subtotal</span><span>${fmtBRL(subtotal)}</span></div>
      ${couponDisc > 0 ? `<div class="summary-line discount"><span>Cupom ${esc(state.coupon.code)}</span><span>− ${fmtBRL(couponDisc)}</span></div>` : ""}
      <div class="summary-line">
        <span>Frete ${state.checkout.selectedShipping ? `(${esc(state.checkout.selectedShipping.name)})` : ""}</span>
        <span>${state.checkout.selectedShipping ? (shipCost === 0 ? "Grátis" : fmtBRL(shipCost)) : "A calcular"}</span>
      </div>
      ${pixDisc > 0 ? `<div class="summary-line discount"><span>Desconto Pix (${pixPct}%)</span><span>− ${fmtBRL(pixDisc)}</span></div>` : ""}
      <div class="summary-line total"><span>Total</span><span>${fmtBRL(total)}</span></div>
      <div style="margin-top:12px; font-size:0.74rem; color:var(--ink-muted); text-align:center;">
        🔒 Pagamento integrado via <strong>Mercado Pago</strong> (${state.settings.mp_mode === "production" ? "Produção" : "Ambiente Seguro de Teste"})
      </div>
    </div>`;
}

function renderCheckout() {
  const body = document.getElementById("checkoutModalBody");
  const c = state.checkout;

  if (c.createdOrder) {
    renderOrderConfirmation(c.createdOrder);
    return;
  }

  const stepsHtml = `
    <div class="steps-bar">
      <div class="step-chip ${c.step === 1 ? "active" : c.step > 1 ? "done" : ""}">1. Seus Dados</div>
      <div class="step-chip ${c.step === 2 ? "active" : c.step > 2 ? "done" : ""}">2. Entrega &amp; Frete</div>
      <div class="step-chip ${c.step === 3 ? "active" : ""}">3. Pagamento</div>
    </div>`;

  let formHtml = "";

  if (c.step === 1) {
    formHtml = `
      <form onsubmit="checkoutNext1(event)">
        <div class="form-grid">
          <div class="form-field full">
            <label>Nome Completo *</label>
            <input type="text" id="coName" value="${esc(c.customer.name)}" placeholder="Ex.: Maria Clara Silva" required />
          </div>
          <div class="form-field full">
            <label>E-mail (para receber confirmação e rastreio) *</label>
            <input type="email" id="coEmail" value="${esc(c.customer.email)}" placeholder="maria@email.com" required />
          </div>
          <div class="form-field">
            <label>WhatsApp com DDD *</label>
            <input type="tel" id="coPhone" value="${esc(c.customer.phone)}" placeholder="(11) 99999-9999" required />
          </div>
          <div class="form-field">
            <label>CPF (para nota e Pix)</label>
            <input type="text" id="coCpf" value="${esc(c.customer.cpf)}" placeholder="000.000.000-00" />
          </div>
        </div>
        <div style="margin-top:20px; display:flex; justify-content:flex-end;">
          <button type="submit" class="btn btn-primary">Continuar para Entrega →</button>
        </div>
      </form>`;
  } else if (c.step === 2) {
    formHtml = `
      <form onsubmit="checkoutNext2(event)">
        <div class="form-grid">
          <div class="form-field">
            <label>CEP *</label>
            <div style="display:flex; gap:8px;">
              <input type="text" id="coCep" value="${esc(c.address.cep)}" placeholder="01310-100" maxlength="9" required style="flex:1;" />
              <button type="button" class="btn btn-soft btn-sm" onclick="lookupCheckoutCep()">Buscar</button>
            </div>
          </div>
          <div class="form-field">
            <label>Número *</label>
            <input type="text" id="coNumber" value="${esc(c.address.number)}" placeholder="123" required />
          </div>
          <div class="form-field full">
            <label>Rua / Avenida *</label>
            <input type="text" id="coAddr" value="${esc(c.address.address)}" placeholder="Preenchido automaticamente pelo CEP" required />
          </div>
          <div class="form-field">
            <label>Bairro</label>
            <input type="text" id="coNeigh" value="${esc(c.address.neighborhood)}" />
          </div>
          <div class="form-field">
            <label>Complemento</label>
            <input type="text" id="coComp" value="${esc(c.address.complement)}" placeholder="Apto, bloco..." />
          </div>
          <div class="form-field">
            <label>Cidade *</label>
            <input type="text" id="coCity" value="${esc(c.address.city)}" required />
          </div>
          <div class="form-field">
            <label>Estado (UF) *</label>
            <input type="text" id="coState" value="${esc(c.address.state)}" maxlength="2" placeholder="SP" required />
          </div>
        </div>

        <div style="margin-top:18px;">
          <label style="font-size:0.8rem; font-weight:700; display:block; margin-bottom:8px;">Modalidade de Entrega</label>
          <div id="coShippingList">
            ${c.shippingOptions.length
              ? c.shippingOptions.map((o) => `
                <label class="radio-card ${c.selectedShipping && c.selectedShipping.id === o.id ? "selected" : ""}" onclick="selectShippingOpt('${o.id}')">
                  <div>
                    <strong>${esc(o.name)}</strong> <span class="badge-pill" style="margin-left:6px;">${esc(o.badge)}</span>
                    <div style="font-size:0.76rem; color:var(--ink-muted);">${esc(o.carrier)} • ${esc(o.days)}</div>
                  </div>
                  <strong style="color:${o.price === 0 ? "var(--sage)" : "var(--ink)"};">${o.price === 0 ? "Grátis" : fmtBRL(o.price)}</strong>
                </label>`).join("")
              : `<div style="padding:12px; border-radius:10px; background:var(--bg-ivory); font-size:0.82rem; color:var(--ink-muted);">Informe o CEP e clique em <strong>Buscar</strong> para ver as opções de frete.</div>`}
          </div>
        </div>

        <div style="margin-top:20px; display:flex; justify-content:space-between;">
          <button type="button" class="btn btn-outline" onclick="state.checkout.step=1; renderCheckout();">← Voltar</button>
          <button type="submit" class="btn btn-primary">Ir para Pagamento →</button>
        </div>
      </form>`;
  } else if (c.step === 3) {
    const subtotal = getCartSubtotal();
    const couponDisc = state.coupon ? state.coupon.discount : 0;
    const shipCost = c.selectedShipping ? c.selectedShipping.price : 0;
    const afterCoupon = Math.max(0, subtotal - couponDisc);
    const pixPct = state.settings.pix_discount_percent || 5;
    const pixTotal = Math.max(1, afterCoupon * (1 - pixPct / 100) + shipCost);
    const cardTotal = Math.max(1, afterCoupon + shipCost);
    const maxInst = state.settings.max_installments || 3;

    formHtml = `
      <div>
        <label class="radio-card ${c.paymentMethod === "pix" ? "selected" : ""}" onclick="selectPaymentMethod('pix')">
          <div>
            <strong>Pix Instantâneo (Mercado Pago)</strong>
            <span class="badge-pill" style="background:var(--sage-soft); color:var(--sage); margin-left:6px;">${pixPct}% OFF</span>
            <div style="font-size:0.76rem; color:var(--ink-muted);">QR Code e Copia-e-Cola gerados na hora com aprovação imediata</div>
          </div>
          <strong style="color:var(--sage);">${fmtBRL(pixTotal)}</strong>
        </label>

        <label class="radio-card ${c.paymentMethod === "card" ? "selected" : ""}" onclick="selectPaymentMethod('card')">
          <div>
            <strong>Cartão de Crédito (Mercado Pago)</strong>
            <div style="font-size:0.76rem; color:var(--ink-muted);">Parcele em até ${maxInst}x sem juros com proteção de compra</div>
          </div>
          <strong>${fmtBRL(cardTotal)}</strong>
        </label>

        ${c.paymentMethod === "card" ? `
          <div style="background:var(--bg-ivory); border:1px solid var(--border); border-radius:14px; padding:14px; margin:12px 0;">
            <div class="form-field">
              <label>Parcelamento no Cartão</label>
              <select id="coInstallments" onchange="state.checkout.installments = Number(this.value)">
                ${Array.from({ length: maxInst }, (_, idx) => {
                  const n = idx + 1;
                  return `<option value="${n}" ${c.installments === n ? "selected" : ""}>${n}x de ${fmtBRL(cardTotal / n)} sem juros</option>`;
                }).join("")}
              </select>
            </div>
            <p style="font-size:0.75rem; color:var(--ink-muted); margin:8px 0 0;">
              ${state.settings.mp_configured
                ? "Ao confirmar, você será direcionada ao ambiente oficial do Mercado Pago para concluir com segurança."
                : "Modo de Demonstração ativo: seu pedido será finalizado instantaneamente para você testar toda a loja e o painel admin."}
            </p>
          </div>` : ""}

        <div class="form-field" style="margin-top:12px;">
          <label>Observações do pedido (ex.: bilhete de presente)</label>
          <textarea id="coNotes" rows="2" placeholder="Opcional: escreva um recadinho caso seja presente...">${esc(c.notes)}</textarea>
        </div>

        <div style="margin-top:20px; display:flex; justify-content:space-between; gap:10px;">
          <button type="button" class="btn btn-outline" onclick="state.checkout.step=2; renderCheckout();">← Voltar</button>
          <button type="button" class="btn btn-primary" id="btnFinishOrder" onclick="submitOrder()">
            ${c.paymentMethod === "pix" ? "Gerar Pix e Finalizar Pedido" : "Confirmar Pedido com Cartão"}
          </button>
        </div>
      </div>`;
  }

  body.innerHTML = `${stepsHtml}<div class="checkout-layout"><div>${formHtml}</div>${buildCheckoutSummaryHTML()}</div>`;
}

function checkoutNext1(e) {
  e.preventDefault();
  state.checkout.customer = {
    name: document.getElementById("coName").value.trim(),
    email: document.getElementById("coEmail").value.trim(),
    phone: document.getElementById("coPhone").value.trim(),
    cpf: document.getElementById("coCpf").value.trim(),
  };
  state.checkout.step = 2;
  renderCheckout();
}

async function lookupCheckoutCep() {
  const cepVal = document.getElementById("coCep").value;
  state.checkout.address.cep = cepVal;
  const res = await fetch("/api/shipping/calculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cep: cepVal, subtotal: getCartSubtotal() }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "CEP inválido.");

  const info = data.cep_info || {};
  state.checkout.address = {
    ...state.checkout.address,
    cep: info.cep || cepVal,
    address: info.address || document.getElementById("coAddr").value,
    neighborhood: info.neighborhood || document.getElementById("coNeigh").value,
    city: info.city || document.getElementById("coCity").value,
    state: info.state || document.getElementById("coState").value,
    number: document.getElementById("coNumber").value,
    complement: document.getElementById("coComp").value,
  };
  state.checkout.shippingOptions = data.options || [];
  state.checkout.selectedShipping = data.options[0] || null;
  renderCheckout();
}

function selectShippingOpt(optId) {
  const found = state.checkout.shippingOptions.find((o) => o.id === optId);
  if (found) {
    state.checkout.selectedShipping = found;
    // Preserve typed fields before re-render
    state.checkout.address.number = document.getElementById("coNumber")?.value || state.checkout.address.number;
    state.checkout.address.complement = document.getElementById("coComp")?.value || state.checkout.address.complement;
    state.checkout.address.address = document.getElementById("coAddr")?.value || state.checkout.address.address;
    state.checkout.address.neighborhood = document.getElementById("coNeigh")?.value || state.checkout.address.neighborhood;
    state.checkout.address.city = document.getElementById("coCity")?.value || state.checkout.address.city;
    state.checkout.address.state = document.getElementById("coState")?.value || state.checkout.address.state;
    renderCheckout();
  }
}

async function checkoutNext2(e) {
  e.preventDefault();
  state.checkout.address = {
    cep: document.getElementById("coCep").value.trim(),
    address: document.getElementById("coAddr").value.trim(),
    number: document.getElementById("coNumber").value.trim(),
    complement: document.getElementById("coComp").value.trim(),
    neighborhood: document.getElementById("coNeigh").value.trim(),
    city: document.getElementById("coCity").value.trim(),
    state: document.getElementById("coState").value.trim().toUpperCase(),
  };

  if (!state.checkout.selectedShipping) {
    const res = await fetch("/api/shipping/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cep: state.checkout.address.cep, subtotal: getCartSubtotal() }),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.error || "Calcule o frete com um CEP válido.");
    state.checkout.shippingOptions = data.options || [];
    state.checkout.selectedShipping = data.options[0] || null;
  }

  state.checkout.step = 3;
  renderCheckout();
}

function selectPaymentMethod(method) {
  state.checkout.paymentMethod = method;
  state.checkout.notes = document.getElementById("coNotes")?.value || state.checkout.notes;
  renderCheckout();
}

async function submitOrder() {
  const btn = document.getElementById("btnFinishOrder");
  btn.disabled = true;
  btn.textContent = "Processando pedido...";
  state.checkout.notes = document.getElementById("coNotes")?.value || "";

  try {
    const res = await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        items: state.cart.map((i) => ({ product_id: i.product_id, quantity: i.quantity })),
        customer: state.checkout.customer,
        address: state.checkout.address,
        shipping: state.checkout.selectedShipping,
        payment_method: state.checkout.paymentMethod,
        coupon_code: state.coupon ? state.coupon.code : "",
        notes: state.checkout.notes,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      btn.disabled = false;
      btn.textContent = "Tentar Novamente";
      return showToast(data.error || "Erro ao criar pedido.");
    }

    state.checkout.createdOrder = data.order;
    state.cart = [];
    state.coupon = null;
    saveCart();
    fetchFilteredProducts(); // update stock counts
    renderOrderConfirmation(data.order);
  } catch (err) {
    btn.disabled = false;
    btn.textContent = "Tentar Novamente";
    showToast("Falha de conexão ao finalizar pedido.");
  }
}

/* Crisp deterministic visual QR-style SVG generator for Demo EMV Pix payloads */
function generateVisualQrSvg(seedText) {
  const size = 25;
  let hash = 2166136261;
  for (let i = 0; i < seedText.length; i++) {
    hash ^= seedText.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const nextBit = () => {
    hash ^= hash << 13;
    hash ^= hash >>> 17;
    hash ^= hash << 5;
    return (hash >>> 0) % 2 === 0;
  };
  const inFinder = (r, c) =>
    (r < 7 && c < 7) || (r < 7 && c >= size - 7) || (r >= size - 7 && c < 7);

  let rects = "";
  const drawFinder = (ox, oy) => {
    rects += `<rect x="${ox}" y="${oy}" width="7" height="7" fill="#2E2226"/>`;
    rects += `<rect x="${ox + 1}" y="${oy + 1}" width="5" height="5" fill="#FFFFFF"/>`;
    rects += `<rect x="${ox + 2}" y="${oy + 2}" width="3" height="3" fill="#2E2226"/>`;
  };
  drawFinder(0, 0);
  drawFinder(size - 7, 0);
  drawFinder(0, size - 7);

  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (inFinder(r, c)) continue;
      if ((r === 7 && c < 8) || (c === 7 && r < 8) || (r === 7 && c >= size - 8) || (c === size - 8 && r < 8) || (r === size - 8 && c < 8) || (c === 7 && r >= size - 8)) continue;
      if (nextBit()) {
        rects += `<rect x="${c}" y="${r}" width="1" height="1" fill="#2E2226"/>`;
      }
    }
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}" width="186" height="186" shape-rendering="crispEdges"><rect width="${size}" height="${size}" fill="#FFF"/>${rects}</svg>`;
}

function renderOrderConfirmation(order) {
  const body = document.getElementById("checkoutModalBody");
  const isPaid = order.payment_status === "approved";
  const cleanPhone = String(state.settings.whatsapp || "5511999999999").replace(/\D/g, "");
  const waText = encodeURIComponent(`Olá A&M Cosméticos! Acabei de fazer o pedido ${order.order_code} no valor de ${fmtBRL(order.total)}.`);

  let paymentBlock = "";
  if (order.payment_method === "pix" && !isPaid) {
    const qrVisual = order.pix_qr_code_base64
      ? `<img src="data:image/png;base64,${order.pix_qr_code_base64}" alt="QR Code Pix" style="width:186px; height:186px;" />`
      : generateVisualQrSvg(order.pix_qr_code || order.order_code);

    paymentBlock = `
      <div class="pix-box">
        <span class="badge-pill" style="margin:0 auto 8px;">Pix Copia e Cola • ${fmtBRL(order.total)}</span>
        <p style="font-size:0.84rem; color:var(--ink-soft); margin:4px 0 8px;">Escaneie o QR Code no app do seu banco ou copie o código abaixo:</p>
        <div class="pix-qr-wrap">${qrVisual}</div>
        <div class="pix-code-box" id="pixCodeDisplay">${esc(order.pix_qr_code)}</div>
        <div style="display:flex; justify-content:center; gap:10px; flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" onclick="copyText('${esc(order.pix_qr_code)}', 'Código Pix copiado!')">Copiar Código Pix</button>
          ${order.payment_provider.includes("demo") ? `<button class="btn btn-soft btn-sm" onclick="simulateDemoPayment('${esc(order.order_code)}')">✓ Simular Pagamento Aprovado (Teste)</button>` : ""}
        </div>
      </div>`;
  } else if (order.checkout_url && !isPaid) {
    paymentBlock = `
      <div class="pix-box">
        <p style="font-size:0.9rem; margin-top:0;">Clique abaixo para concluir o pagamento no ambiente oficial do Mercado Pago:</p>
        <a href="${esc(order.checkout_url)}" target="_blank" rel="noopener" class="btn btn-primary">Pagar no Mercado Pago (${fmtBRL(order.total)})</a>
      </div>`;
  } else if (isPaid) {
    paymentBlock = `
      <div class="pix-box" style="background:var(--sage-soft); border-color:#B4D7C8;">
        <strong style="color:var(--sage); font-size:1.05rem;">✓ Pagamento Confirmado com Sucesso!</strong>
        <p style="font-size:0.84rem; color:var(--ink-soft); margin:6px 0 0;">Já estamos separando suas fragrâncias com todo carinho.</p>
      </div>`;
  }

  body.innerHTML = `
    <div style="text-align:center; max-width:620px; margin:0 auto;">
      <span class="eyebrow-pill">✦ Pedido Registrado</span>
      <h2 style="font-family:var(--font-serif); font-size:2.1rem; margin:4px 0;">Obrigada, ${esc(order.customer_name.split(" ")[0])}!</h2>
      <p style="color:var(--ink-soft); margin:4px 0 12px;">Seu pedido <strong>${esc(order.order_code)}</strong> foi criado no valor de <strong>${fmtBRL(order.total)}</strong>.</p>
      ${paymentBlock}
      <div style="display:flex; justify-content:center; gap:10px; flex-wrap:wrap; margin-top:18px;">
        <button class="btn btn-outline btn-sm" onclick="closeModal('checkoutModal'); openTrackModal('${esc(order.order_code)}');">Acompanhar Pedido</button>
        <a href="https://wa.me/${cleanPhone}?text=${waText}" target="_blank" rel="noopener" class="btn btn-dark btn-sm">Enviar no WhatsApp da Loja</a>
      </div>
    </div>`;
}

async function simulateDemoPayment(orderCode) {
  const res = await fetch(`/api/orders/${encodeURIComponent(orderCode)}/simulate-payment`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Erro ao simular aprovação.");
  state.checkout.createdOrder = { ...state.checkout.createdOrder, ...data.order };
  showToast("Pagamento aprovado no modo demonstração!");
  renderOrderConfirmation(state.checkout.createdOrder);
}

/* ---------- Order Tracking ---------- */
function openTrackModal(prefill = "") {
  openModal("trackModal");
  if (prefill) {
    document.getElementById("trackInput").value = prefill;
    trackOrder();
  }
}

async function trackOrder() {
  const q = document.getElementById("trackInput").value.trim();
  const out = document.getElementById("trackResults");
  if (!q) return showToast("Digite o código do pedido ou seu e-mail.");
  out.innerHTML = `<p style="font-size:0.84rem; color:var(--ink-muted);">Consultando pedido...</p>`;

  const res = await fetch(`/api/orders/track?q=${encodeURIComponent(q)}`);
  const data = await res.json();
  if (!res.ok) {
    out.innerHTML = `<div style="padding:14px; border-radius:12px; background:#FDF0F2; color:var(--danger); font-size:0.84rem;">${esc(data.error)}</div>`;
    return;
  }

  const stages = [
    { key: "recebido", label: "Pedido Recebido" },
    { key: "pago", label: "Pago" },
    { key: "preparando", label: "Em Preparação" },
    { key: "enviado", label: "Enviado" },
    { key: "entregue", label: "Entregue" },
  ];
  const stageIdxMap = { recebido: 0, preparando: 2, enviado: 3, entregue: 4, cancelado: -1 };

  out.innerHTML = (data.orders || [])
    .map((o) => {
      let curIdx = stageIdxMap[o.order_status] ?? 0;
      if (o.payment_status === "approved" && curIdx < 1) curIdx = 1;
      return `
      <div style="border:1px solid var(--border); border-radius:16px; padding:18px; margin-bottom:14px; background:var(--surface);">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div>
            <strong style="font-size:1rem;">Pedido ${esc(o.order_code)}</strong>
            <div style="font-size:0.76rem; color:var(--ink-muted);">${esc(o.created_at)} • ${esc(o.shipping_city)}/${esc(o.shipping_state)}</div>
          </div>
          <span class="badge-pill" style="background:${o.payment_status === "approved" ? "var(--sage-soft)" : "var(--bg-blush)"}; color:${o.payment_status === "approved" ? "var(--sage)" : "var(--rose-dark)"};">
            ${o.payment_status === "approved" ? "Pagamento Aprovado" : "Aguardando Pagamento"}
          </span>
        </div>

        <div class="timeline">
          ${stages.map((st, idx) => `<div class="timeline-step ${idx <= curIdx ? "active" : ""}">${st.label}</div>`).join("")}
        </div>

        ${o.tracking_code ? `<div style="padding:10px 14px; background:var(--bg-ivory); border-radius:10px; font-size:0.82rem; display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
          <span>Código de Rastreio: <strong>${esc(o.tracking_code)}</strong></span>
          <button class="btn btn-soft btn-sm" onclick="copyText('${esc(o.tracking_code)}', 'Rastreio copiado!')">Copiar</button>
        </div>` : ""}

        <div style="font-size:0.82rem; color:var(--ink-soft);">
          ${(o.items || []).map((it) => `<div>• ${it.quantity}x ${esc(it.product_name)} — ${fmtBRL(it.subtotal)}</div>`).join("")}
        </div>
        <div style="margin-top:10px; padding-top:10px; border-top:1px solid var(--border); display:flex; justify-content:space-between; font-size:0.86rem;">
          <span>${esc(o.shipping_method)}</span>
          <strong>Total: ${fmtBRL(o.total)}</strong>
        </div>
      </div>`;
    })
    .join("");
}

/* ---------- Helpers ---------- */
function copyText(text, successMsg) {
  navigator.clipboard?.writeText(text).then(
    () => showToast(successMsg || "Copiado!"),
    () => showToast("Selecione e copie o código manualmente.")
  );
}

function openModal(id) {
  document.getElementById("overlay").classList.add("open");
  document.getElementById(id).classList.add("open");
}

function closeModal(id) {
  document.getElementById(id).classList.remove("open");
  if (!document.querySelector(".modal.open") && !document.getElementById("cartDrawer").classList.contains("open")) {
    document.getElementById("overlay").classList.remove("open");
  }
}

function toggleMobileMenu() {
  document.getElementById("mobileNavDrawer")?.classList.toggle("open");
}

function closeMobileMenu() {
  document.getElementById("mobileNavDrawer")?.classList.remove("open");
}

function closeAllOverlays() {
  closeMobileMenu();
  document.querySelectorAll(".modal.open").forEach((m) => m.classList.remove("open"));
  document.getElementById("cartDrawer").classList.remove("open");
  document.getElementById("overlay").classList.remove("open");
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeAllOverlays();
});

initStore();
