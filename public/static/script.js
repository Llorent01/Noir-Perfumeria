/* ============================================================
   NOIR — script.js
   Reemplaza WHATSAPP_NUMBER por tu número real (con indicativo,
   sin +, sin espacios). Ej: Colombia = 57 3001234567
   ============================================================ */
const WHATSAPP_NUMBER = "573217781365";

/* ============================================================
   DATOS DE PRODUCTOS
   Un perfume = un producto. Las presentaciones son variantes:
     price5, price10  -> siempre el foco principal (decants)
     price15, price20 -> opcionales, agrégalos solo si ofreces
                          esa fragancia en esos tamaños
     full100           -> precio del frasco completo (100 ML).
                          null/ausente = esa fragancia solo
                          existe en decant, sin frasco completo
   Todas las presentaciones se eligen dentro de "Ver fragancia".
   ============================================================ */
let PRODUCTS = [];

const TICKER_MESSAGES = [
  "Perfumes 100% originales", "Decants de 5 ML y 10 ML",
  "Envíos a toda Colombia", "Empaque discreto y cuidado",
  "Prueba antes de comprar el frasco completo", "Fraccionado artesanal"
];

/* ============================================================
   HELPERS
   ============================================================ */
const fmt = n => "$" + Number(n).toLocaleString("es-CO");
const byId = id => PRODUCTS.find(p => p.id === id);

function waLink(message){
  return "https://wa.me/" + WHATSAPP_NUMBER + "?text=" + encodeURIComponent(message);
}

// De cada frasco siempre se saca un decant de 5 ML para muestras
const ML_MUESTRA = 5;

// Si el carrito pide más decants de los que salen de un frasco, devuelve un aviso (o "" si todo está bien)
function avisoDecants(){
  const pedidos = {};
  cart.forEach(c => {
    if (c.size === "100") return; // el frasco completo no cuenta
    pedidos[c.id] = (pedidos[c.id] || 0) + Number(c.size) * c.qty;
  });

  const avisos = [];
  Object.keys(pedidos).forEach(id => {
    const p = byId(Number(id));
    const frasco = p.fullMl || 100;
    const disponibles = frasco - ML_MUESTRA;
    if (pedidos[id] > disponibles){
      avisos.push(`• ${p.name}: pediste ${pedidos[id]} ML en decants. De un frasco de ${frasco} ML salen como máximo ${Math.floor(disponibles / 5)} decants de 5 ML o ${Math.floor(disponibles / 10)} de 10 ML, porque siempre sacamos 5 ML para muestras.`);
    }
  });

  if (avisos.length === 0) return "";
  return "Ojo con la cantidad:\n\n" + avisos.join("\n\n") + "\n\nPuede que no tengamos esa cantidad disponible. ¿Quieres continuar de todos modos?";
}

function svgDecant(){
  return `<svg class="ripple-svg" viewBox="0 0 120 160"><g class="bottle">
    <rect x="30" y="40" width="60" height="105" rx="5"/>
    <rect x="48" y="16" width="24" height="26" rx="2"/>
    <rect x="42" y="4" width="36" height="14" rx="3" class="bottle-cap"/>
    <line x1="38" y1="72" x2="82" y2="72" stroke-width=".6"/>
    <line x1="38" y1="92" x2="82" y2="92" stroke-width=".6"/>
    <line x1="38" y1="112" x2="82" y2="112" stroke-width=".6"/>
  </g></svg>`;
}
function svgFull(){
  return `<svg class="ripple-svg" viewBox="0 0 120 170"><g class="bottle">
    <rect x="18" y="46" width="84" height="112" rx="6"/>
    <rect x="44" y="14" width="32" height="34" rx="3"/>
    <rect x="36" y="2" width="48" height="14" rx="3" class="bottle-cap"/>
    <line x1="28" y1="82" x2="92" y2="82" stroke-width=".6"/>
    <line x1="28" y1="102" x2="92" y2="102" stroke-width=".6"/>
    <line x1="28" y1="122" x2="92" y2="122" stroke-width=".6"/>
  </g></svg>`;
}

/* ============================================================
   STATE
   ============================================================ */
let cart = []; // {id, size:'5'|'10'|'100', qty}
let ultimoAgregado = null; // "id|tamaño" de lo último que se agregó, para animar su fila

// El carrito se guarda en el navegador para que no se pierda al cambiar de página
function guardarCarrito(){
  try { localStorage.setItem("noir_carrito", JSON.stringify(cart)); } catch (e) {}
}

function cargarCarrito(){
  try {
    const guardado = JSON.parse(localStorage.getItem("noir_carrito") || "[]");
    // solo quedan los perfumes que todavía existen y las cantidades válidas
    cart = guardado.filter(c => byId(c.id) && priceFor(byId(c.id), c.size) && c.qty > 0 && c.qty <= 99);
  } catch (e) {
    cart = [];
  }
}
let selectedSize = {}; // productId -> '5' | '10'  (per card selection)

/* ============================================================
   DOM REFS
   ============================================================ */
const $ = sel => document.querySelector(sel);
const $$ = sel => Array.from(document.querySelectorAll(sel));

const bestsellerRail = $("#bestsellerRail");
const catalogGrid    = $("#catalogGrid");

/* ============================================================
   CARD BUILDERS
   ============================================================ */
// Tamaño con el que arranca cada card: 100 ML por defecto (según lo
// pedido), y si esa fragancia no tiene frasco completo, cae a 5 ML.
function defaultSizeFor(p){
  if (p.full100) return "100";
  if (p.price5) return "5";
  return "10";
}

// El "frasco completo" se guarda con la clave "100", pero puede tener otros ML (p. ej. 75)
function mlDe(p, size){
  return size === "100" ? (p.fullMl || 100) : size;
}

function sizeBoxesHTML(p, activeSize){
  const entries = [];
  if (p.full100) entries.push({ size: "100", price: priceFor(p, "100") });
  if (p.price5)  entries.push({ size: "5",   price: p.price5 });
  if (p.price10) entries.push({ size: "10",  price: p.price10 });
  return `
  <div class="size-boxes" data-id="${p.id}">
    ${entries.map(e => `
    <button type="button" class="size-box ${activeSize === e.size ? "active" : ""}" data-size="${e.size}">
      <span class="size-box-ml">${mlDe(p, e.size)} ML</span>
      <span class="size-box-price">${fmt(e.price)}</span>
    </button>`).join("")}
  </div>`;
}

function cardPriceHTML(p, size, price){
  return `<span class="card-price-size">${mlDe(p, size)} ML —</span> <span class="card-price-amount">${fmt(price)}</span>${ofertaHTML(p, size)}`;
}

// El frasco completo puede tener una oferta que pone el administrador
function hayOferta(p, size){
  return size === "100" && !!p.offer100;
}

function ofertaHTML(p, size){
  if (!hayOferta(p, size)) return "";
  return `<span class="oferta-linea">
    <s class="oferta-tachado">${fmt(p.full100)}</s>
    <span class="oferta-etiqueta">${p.offerLabel}</span>
    <span class="oferta-ahorro">Ahorras ${fmt(p.full100 - p.offer100)}</span>
  </span>`;
}

// En la ficha de un decant avisa si hay un combo en el que entra
function promoNotaHTML(p, size){
  if (size === "100") return "";
  const promo = PROMOS.find(x => x.ml === Number(size) && x.rules.some(r => r.type === p.type));
  if (!promo) return "";
  return `<span class="promo-nota">Promoción: ${textoCombo(promo)}</span>`;
}

function priceFor(p, size){
  if (size === "100") return p.offer100 || p.full100;
  return p["price" + size];
}

// Disponibilidad: el administrador marca cada perfume como Disponible
// o Agotado desde el panel (campo "disponible" de la base de datos).
function isEffectivelyInStock(p){
  return p.inStock !== false;
}

// Todas las presentaciones que un perfume realmente ofrece, en el orden
// en que deben mostrarse: primero 5/10 ML (foco del negocio), luego
// 15/20 ML si existen, y al final 100 ML como alternativa secundaria.
function variantList(p){
  const list = [];
  if (p.price5)  list.push({ size: "5",   price: p.price5,  tier: "primary" });
  if (p.price10) list.push({ size: "10",  price: p.price10, tier: "primary" });
  if (p.price15) list.push({ size: "15",  price: p.price15, tier: "secondary" });
  if (p.price20) list.push({ size: "20",  price: p.price20, tier: "secondary" });
  if (p.full100) list.push({ size: "100", price: priceFor(p, "100"), tier: "full" });
  return list;
}

/* ============================================================
   FAVORITOS (se guardan en este navegador)
   ============================================================ */
function leerFavoritos(){
  try { return JSON.parse(localStorage.getItem("noir_favoritos") || "[]"); }
  catch (e) { return []; }
}

function esFavorito(id){ return leerFavoritos().includes(id); }

function cambiarFavorito(id){
  let lista = leerFavoritos();
  lista = lista.includes(id) ? lista.filter(x => x !== id) : lista.concat(id);
  try { localStorage.setItem("noir_favoritos", JSON.stringify(lista)); } catch (e) {}
  return lista.includes(id);
}

function favBtnHTML(id){
  const activo = esFavorito(id);
  return `<button type="button" class="fav-btn ${activo ? "activo" : ""}" data-id="${id}" aria-pressed="${activo}" aria-label="${activo ? "Quitar de favoritos" : "Guardar en favoritos"}">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.6a4.3 4.3 0 0 1 7.5 2.7c0 5.6-7.5 10.2-7.5 10.2z"/></svg>
  </button>`;
}

// pinta todos los corazones de ese perfume (card, ficha, etc.)
function pintarFavorito(id, activo){
  document.querySelectorAll(`.fav-btn[data-id="${id}"]`).forEach(b => {
    b.classList.toggle("activo", activo);
    b.setAttribute("aria-pressed", activo);
    b.setAttribute("aria-label", activo ? "Quitar de favoritos" : "Guardar en favoritos");
  });
}

function alTocarFavorito(btn){
  const id = Number(btn.dataset.id);
  const activo = cambiarFavorito(id);
  pintarFavorito(id, activo);
  if (activo) showToast("Guardado en tus favoritos");
  if (typeof favoritosOnly !== "undefined" && favoritosOnly && !activo && $("#catalogGrid")) applyFilters();
}

function attachFavEvents(scopeEl){
  scopeEl.querySelectorAll(".fav-btn").forEach(btn => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      alTocarFavorito(btn);
    });
  });
}

// mensaje de WhatsApp para pedir que les avisen cuando vuelva un agotado
function avisameLink(p){
  return waLink(`Hola, quiero que me avisen cuando vuelva ${p.name} (${p.brand})`);
}

function decantCard(p, mode){
  // mode: 'full' -> add to cart + whatsapp buttons (featured / bestsellers)
  // mode: 'catalog' -> "Ver fragancia" button
  const size = selectedSize[p.id] || defaultSizeFor(p);
  const price = priceFor(p, size);
  const inStock = isEffectivelyInStock(p);

  // "Más vendido" y "Agotado" son estados independientes: una fragancia
  // puede ser ambas cosas a la vez (sigue siendo más vendida aunque
  // se haya agotado momentáneamente).
  const badges = `<div class="card-badges">
    ${p.bestSeller ? `<span class="card-badge">Más vendido</span>` : ""}
    ${!inStock ? `<span class="card-badge badge-outline">Agotado</span>` : ""}
  </div>
  ${favBtnHTML(p.id)}`;

  const actions = mode === "full"
    ? `<div class="card-actions">
         <button type="button" class="btn btn-primary btn-sm add-cart-btn" data-id="${p.id}" ${!inStock ? "disabled" : ""}>${inStock ? "Agregar al carrito" : "Agotado"}</button>
         <a class="btn btn-whatsapp btn-sm quick-wa-btn" data-id="${p.id}" target="_blank" rel="noopener" ${!inStock ? 'disabled aria-disabled="true"' : ""}>
           <img src="/static/assets/whatsapp.svg" alt="" aria-hidden="true">
           ${inStock ? "Comprar por WhatsApp" : "Agotado"}
         </a>
       </div>`
    : `<div class="card-actions">
         ${inStock
           ? `<button type="button" class="btn btn-primary btn-sm btn-block add-cart-btn" data-id="${p.id}">Agregar al carrito</button>`
           : `<a class="btn btn-whatsapp btn-sm btn-block avisame-btn" data-id="${p.id}" href="${avisameLink(p)}" target="_blank" rel="noopener">Avísame cuando vuelva</a>`}
         <button type="button" class="btn btn-outline btn-sm btn-block view-btn" data-id="${p.id}">Ver fragancia</button>
       </div>`;

  return `
  <article class="card" data-card-id="${p.id}" tabindex="0" role="button" aria-label="Ver ${p.name}">
    <div class="card-media">
      ${badges}
      <img src="${p.image}" alt="${p.name}" loading="lazy" decoding="async">
    </div>
    <div class="card-body">
      <span class="card-brand">${p.brand}</span>
      <h3 class="card-name">${p.name}</h3>
      <span class="card-family">${p.family}</span>
      <div class="card-price">${cardPriceHTML(p, size, price)}</div>
      <div class="size-label">Tamaño: <strong>${mlDe(p, size)} ML</strong></div>
      ${sizeBoxesHTML(p, size)}
      ${actions}
    </div>
  </article>`;
}

/* ============================================================
   RENDER
   ============================================================ */
function renderBestsellers(){
  const items = PRODUCTS.filter(p => p.bestSeller);
  bestsellerRail.innerHTML = items.map(p => decantCard(p, "full")).join("");
}

function renderCatalog(list){
  catalogGrid.innerHTML = list.length
    ? list.map(p => decantCard(p, "catalog")).join("")
    : `<p class="empty-state">No encontramos fragancias con esos filtros. Intenta ajustar tu búsqueda.</p>`;
  // cada card entra un poquito después de la anterior (máximo 8 escalones)
  catalogGrid.querySelectorAll(".card").forEach((card, i) => card.style.setProperty("--i", Math.min(i, 7)));
  $("#filtersCount").textContent = list.length ? `${list.length} fragancias` : "";
}

function renderTicker(){
  const seq = [...TICKER_MESSAGES, ...TICKER_MESSAGES];
  $("#tickerTrack").innerHTML = seq.map(t => `<span class="ticker-item">${t}</span>`).join("");
}

// "Aromático Fresco" y "aromatico fresco" cuentan como la misma familia
function claveFamilia(texto){
  return texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
}

function populateFilters(){
  const brands = [...new Set(PRODUCTS.map(p => p.brand))].sort();
  const familias = {};
  PRODUCTS.forEach(p => { if (!familias[claveFamilia(p.family)]) familias[claveFamilia(p.family)] = p.family; });
  const families = Object.keys(familias).sort();
  const brandSel = $("#filterBrand");
  const familySel = $("#filterFamily");
  brands.forEach(b => brandSel.insertAdjacentHTML("beforeend", `<option value="${b}">${b}</option>`));
  families.forEach(f => familySel.insertAdjacentHTML("beforeend", `<option value="${f}">${familias[f]}</option>`));
}

/* ============================================================
   FILTERS
   ============================================================ */
let bestsellerOnly = false;
let stockOnly = false;
let favoritosOnly = false;

function applyFilters(){
  const brand = $("#filterBrand").value;
  const gender = $("#filterGender").value;
  const family = $("#filterFamily").value;
  const priceRange = $("#filterPrice").value;
  const query = $("#catalogSearch").value.trim().toLowerCase();

  let list = PRODUCTS.filter(p => {
    if (brand && p.brand !== brand) return false;
    if (gender && p.gender !== gender) return false;
    if (family && claveFamilia(p.family) !== family) return false;
    if (bestsellerOnly && !p.bestSeller) return false;
    if (stockOnly && !isEffectivelyInStock(p)) return false;
    if (favoritosOnly && !esFavorito(p.id)) return false;
    if (query && !(p.name.toLowerCase().includes(query) || p.brand.toLowerCase().includes(query))) return false;
    if (priceRange){
      const [min, max] = priceRange.split("-").map(Number);
      if (p.price5 < min || p.price5 > max) return false;
    }
    return true;
  });

  const orden = $("#filterSort").value;
  const precioBase = p => p.price5 != null ? p.price5 : p.full100;
  if (orden === "nuevos") list.sort((a, b) => b.id - a.id);
  if (orden === "menor") list.sort((a, b) => precioBase(a) - precioBase(b));
  if (orden === "mayor") list.sort((a, b) => precioBase(b) - precioBase(a));
  if (orden === "nombre") list.sort((a, b) => a.name.localeCompare(b.name, "es"));

  renderCatalog(list);
  attachCatalogCardEvents();
}

/* ============================================================
   CART LOGIC
   ============================================================ */
function addToCart(id, size, qty = 1){
  const p = byId(id);
  if (!p || !isEffectivelyInStock(p)) return; // una fragancia agotada no puede comprarse
  const existing = cart.find(c => c.id === id && c.size === size);
  if (existing){ existing.qty += qty; }
  else { cart.push({ id, size, qty }); }
  ultimoAgregado = id + "|" + size;
  renderCart();
  pulsoCarrito();
  showToast(`${p.name} — ${size} ML agregado al carrito`);
}

// El numerito del carrito late una vez cuando agregas algo
function pulsoCarrito(){
  const el = $("#cartCount");
  el.classList.remove("pulso");
  void el.offsetWidth; // reinicia la animación si se agrega varias veces seguidas
  el.classList.add("pulso");
}

// El botón dice "Añadido" un momento y vuelve a su texto
function confirmarBoton(btn){
  const texto = btn.textContent;
  btn.classList.add("ok");
  btn.textContent = "Añadido";
  setTimeout(() => { btn.classList.remove("ok"); btn.textContent = texto; }, 1400);
}

function removeFromCart(id, size){
  cart = cart.filter(c => !(c.id === id && c.size === size));
  renderCart();
}

function changeQty(id, size, delta){
  const item = cart.find(c => c.id === id && c.size === size);
  if (!item) return;
  item.qty += delta;
  if (item.qty <= 0){ removeFromCart(id, size); return; }
  renderCart();
}

// ---------- Promociones de decants (combos) ----------
let PROMOS = [];
const NOMBRE_TIPO = { arabe: "árabe", disenador: "de diseñador" };

function textoCombo(promo){
  const partes = promo.rules.map(r => `${r.qty} ${r.type === "arabe" ? (r.qty > 1 ? "árabes" : "árabe") : "de diseñador"}`);
  return `${partes.join(" + ")} de ${promo.ml} ML por ${fmt(promo.price)}`;
}

// Cada decant del carrito cuenta como una unidad. Se arman todos los combos posibles
// y lo que sobra se cobra al precio normal. Devuelve los combos, el descuento y una pista.
function calcularPromos(){
  const unidades = [];
  cart.forEach(c => {
    if (c.size === "100") return;
    const p = byId(c.id);
    for (let i = 0; i < c.qty; i++){
      unidades.push({ ml: Number(c.size), tipo: p.type, precio: priceFor(p, c.size), usada: false });
    }
  });
  unidades.sort((a, b) => b.precio - a.precio);

  // primero los combos más grandes
  const ordenadas = PROMOS.slice().sort((a, b) =>
    b.rules.reduce((s, r) => s + r.qty, 0) - a.rules.reduce((s, r) => s + r.qty, 0));

  const combos = [];
  let descuento = 0;
  ordenadas.forEach(promo => {
    let veces = 0, ahorro = 0;
    while (true){
      const tomadas = [];
      let completo = true;
      promo.rules.forEach(r => {
        const libres = unidades.filter(u => !u.usada && u.ml === promo.ml && u.tipo === r.type && !tomadas.includes(u));
        if (libres.length < r.qty){ completo = false; return; }
        libres.slice(0, r.qty).forEach(u => tomadas.push(u));
      });
      if (!completo) break;
      const normal = tomadas.reduce((s, u) => s + u.precio, 0);
      if (normal <= promo.price) break; // el combo no ahorra nada
      tomadas.forEach(u => u.usada = true);
      veces++;
      ahorro += normal - promo.price;
    }
    if (veces){
      combos.push({ promo, veces, ahorro });
      descuento += ahorro;
    }
  });

  // pista: falta poco para completar un combo
  let pista = "";
  for (const promo of ordenadas){
    let faltan = 0, tengo = 0;
    promo.rules.forEach(r => {
      const libres = unidades.filter(u => !u.usada && u.ml === promo.ml && u.tipo === r.type).length;
      tengo += Math.min(libres, r.qty);
      faltan += Math.max(0, r.qty - libres);
    });
    if (tengo > 0 && faltan > 0 && faltan <= 2){
      pista = `Agrega ${faltan} decant${faltan > 1 ? "s" : ""} más y llévate ${textoCombo(promo)}.`;
      break;
    }
  }
  return { combos, descuento, pista };
}

function cartSubtotalSinPromos(){
  return cart.reduce((sum, c) => {
    const p = byId(c.id);
    return sum + priceFor(p, c.size) * c.qty;
  }, 0);
}

function cartTotal(){
  return cartSubtotalSinPromos() - calcularPromos().descuento;
}

function variantLabel(p, size){
  return size === "100" ? `Perfume completo — ${mlDe(p, size)} ML` : `Decant — ${size} ML`;
}

function renderCart(){
  guardarCarrito();
  const countEl = $("#cartCount");
  const totalQty = cart.reduce((s, c) => s + c.qty, 0);
  countEl.textContent = totalQty;

  const itemsEl = $("#cartItems");
  if (!cart.length){
    itemsEl.innerHTML = `<div class="cart-empty">Tu carrito está vacío.<br>Explora nuestros decants y encuentra tu próxima fragancia.</div>`;
  } else {
    itemsEl.innerHTML = cart.map(c => {
      const p = byId(c.id);
      const price = priceFor(p, c.size);
      return `
      <div class="cart-item${ultimoAgregado === c.id + "|" + c.size ? " nuevo" : ""}" data-id="${c.id}" data-size="${c.size}">
        <div class="cart-item-media"><img src="${p.image}" alt="${p.name}"></div>
        <div class="cart-item-info">
          <div class="cart-item-name">${p.name}</div>
          <div class="cart-item-variant">${variantLabel(p, c.size)}</div>
          <div class="cart-item-row">
            <div class="qty-control">
              <button type="button" class="qty-minus">−</button>
              <span>${c.qty}</span>
              <button type="button" class="qty-plus">+</button>
            </div>
            <div class="cart-item-price">${fmt(price * c.qty)}</div>
          </div>
          <button type="button" class="cart-item-remove">Eliminar</button>
        </div>
      </div>`;
    }).join("");
  }

  ultimoAgregado = null;

  const promos = calcularPromos();
  let html = "";
  promos.combos.forEach(c => {
    html += `<div class="cart-promo"><span>${c.promo.name}${c.veces > 1 ? " ×" + c.veces : ""}</span><span>−${fmt(c.ahorro)}</span></div>`;
  });
  if (promos.pista) html += `<p class="cart-promo-pista">${promos.pista}</p>`;
  $("#cartPromos").innerHTML = html;
  $("#cartSubtotal").textContent = fmt(cartSubtotalSinPromos() - promos.descuento);

  const waMsg = buildCartWhatsappMessage();
  $("#cartWhatsappBtn").href = waLink(waMsg);

  attachCartItemEvents();
}

function buildCartWhatsappMessage(){
  if (!cart.length){
    return "Hola, quiero conocer más sobre las fragancias de Noir.";
  }
  let msg = "Hola, quiero realizar este pedido:\n\n";
  cart.forEach(c => {
    const p = byId(c.id);
    const price = priceFor(p, c.size);
    msg += `Perfume: ${p.name}\nPresentación: ${c.size === "100" ? mlDe(p, c.size) + " ML (frasco completo)" : c.size + " ML (decant)"}\nCantidad: ${c.qty}\nPrecio: ${fmt(price * c.qty)}\n\n`;
  });
  calcularPromos().combos.forEach(c => {
    msg += `Promoción: ${c.promo.name}${c.veces > 1 ? " x" + c.veces : ""} (ahorro ${fmt(c.ahorro)})\n`;
  });
  msg += `Total del pedido: ${fmt(cartTotal())}`;
  return msg;
}

function attachCartItemEvents(){
  $$(".cart-item").forEach(el => {
    const id = Number(el.dataset.id);
    const size = el.dataset.size;
    el.querySelector(".qty-minus").addEventListener("click", () => changeQty(id, size, -1));
    el.querySelector(".qty-plus").addEventListener("click", () => changeQty(id, size, 1));
    el.querySelector(".cart-item-remove").addEventListener("click", () => removeFromCart(id, size));
  });
}

/* ============================================================
   CARD EVENTS (size toggle, add to cart, quick whatsapp, view)
   ============================================================ */
function attachSizeBoxEvents(scopeEl){
  scopeEl.querySelectorAll(".size-boxes").forEach(grid => {
    const id = Number(grid.dataset.id);
    grid.querySelectorAll(".size-box").forEach(btn => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const newSize = btn.dataset.size;
        selectedSize[id] = newSize;
        grid.querySelectorAll(".size-box").forEach(b => b.classList.toggle("active", b === btn));
        const card = grid.closest(".card");
        const p = byId(id);
        const price = priceFor(p, newSize);
        const priceEl = card.querySelector(".card-price");
        if (priceEl) priceEl.innerHTML = cardPriceHTML(p, newSize, price);
        const labelStrong = card.querySelector(".size-label strong");
        if (labelStrong) labelStrong.textContent = `${mlDe(p, newSize)} ML`;
      });
    });
  });
}

function attachAddCartEvents(scopeEl){
  scopeEl.querySelectorAll(".add-cart-btn").forEach(btn => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const id = Number(btn.dataset.id);
      const p = byId(id);
      const size = selectedSize[id] || defaultSizeFor(p);
      addToCart(id, size, 1);
      confirmarBoton(btn);
      openCart();
    });
  });
  scopeEl.querySelectorAll(".quick-wa-btn").forEach(btn => {
    btn.addEventListener("click", (e) => e.stopPropagation());
    const id = Number(btn.dataset.id);
    const p = byId(id);
    if (!isEffectivelyInStock(p)) return; // agotado: el botón queda deshabilitado, sin acción
    const size = selectedSize[id] || defaultSizeFor(p);
    const price = priceFor(p, size);
    const presentacion = size === "100" ? `${mlDe(p, size)} ML (frasco completo)` : `${size} ML (decant)`;
    const msg = `Hola, quiero realizar este pedido:\n\nPerfume: ${p.name}\nPresentación: ${presentacion}\nCantidad: 1\nPrecio: ${fmt(price)}`;
    btn.href = waLink(msg);
  });
}

function attachViewEvents(scopeEl){
  scopeEl.querySelectorAll(".view-btn").forEach(btn => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      irAlPerfume(Number(btn.dataset.id));
    });
  });
  scopeEl.querySelectorAll(".card-name").forEach(el => {
    el.style.cursor = "pointer";
    el.addEventListener("click", (e) => {
      e.stopPropagation();
      const card = el.closest("[data-card-id]");
      if (card) irAlPerfume(Number(card.dataset.cardId));
    });
  });
}

// Toda la card es clickeable para abrir la ficha de la fragancia.
// Los controles internos (tamaños, agregar al carrito, whatsapp, ver
// fragancia) detienen la propagación del click para no chocar con esto.
function attachCardClickEvents(scopeEl){
  scopeEl.querySelectorAll(".card[data-card-id]").forEach(card => {
    const id = Number(card.dataset.cardId);
    card.addEventListener("click", () => irAlPerfume(id));
    card.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === " ") && e.target === card){
        e.preventDefault();
        irAlPerfume(id);
      }
    });
  });
}

function attachAllCardEvents(scopeEl){
  attachCardClickEvents(scopeEl);
  attachSizeBoxEvents(scopeEl);
  attachAddCartEvents(scopeEl);
  attachViewEvents(scopeEl);
  attachFavEvents(scopeEl);
  scopeEl.querySelectorAll(".avisame-btn").forEach(a => {
    a.addEventListener("click", (e) => e.stopPropagation());
  });
}

function attachCatalogCardEvents(){ attachAllCardEvents(catalogGrid); }

/* ============================================================
   IR A LA PÁGINA DEL PERFUME
   ============================================================ */
function irAlPerfume(id){
  const p = byId(id);
  if (!p) return;
  // la página abre con el tamaño que ya estaba elegido en la card
  const tamano = selectedSize[id];
  location.href = p.url + (tamano ? "?t=" + tamano : "");
}

/* ============================================================
   CART DRAWER OPEN / CLOSE
   ============================================================ */
function openCart(){
  $("#cartDrawer").classList.add("open");
  $("#overlay").classList.add("open");
  document.body.style.overflow = "hidden";
}
function closeCart(){
  $("#cartDrawer").classList.remove("open");
  $("#overlay").classList.remove("open");
  document.body.style.overflow = "";
}

/* ============================================================
   CARRUSEL "MÁS VENDIDOS"
   ============================================================ */
function initCarousel(){
  const rail = $("#bestsellerRail");
  const prevBtn = $("#carouselPrev");
  const nextBtn = $("#carouselNext");
  const dotsWrap = $("#carouselDots");
  if (!rail || !rail.children.length) return;

  function maxScroll(){ return Math.max(0, rail.scrollWidth - rail.clientWidth); }

  function buildDots(){
    const ms = maxScroll();
    const pages = ms > 4 ? Math.max(2, Math.ceil(rail.scrollWidth / rail.clientWidth)) : 1;
    dotsWrap.innerHTML = Array.from({ length: pages }).map((_, i) =>
      `<button type="button" class="carousel-dot" data-i="${i}" aria-label="Ir al grupo ${i + 1}"></button>`
    ).join("");
    dotsWrap.querySelectorAll(".carousel-dot").forEach(dot => {
      dot.addEventListener("click", () => {
        const i = Number(dot.dataset.i);
        rail.scrollTo({ left: (maxScroll() / Math.max(pages - 1, 1)) * i, behavior: "smooth" });
      });
    });
    updateState();
  }

  function updateState(){
    const ms = maxScroll();
    const dots = dotsWrap.querySelectorAll(".carousel-dot");
    const idx = ms > 0 ? Math.round((rail.scrollLeft / ms) * (dots.length - 1)) : 0;
    dots.forEach((d, i) => d.classList.toggle("active", i === idx));
    if (prevBtn) prevBtn.disabled = rail.scrollLeft <= 4;
    if (nextBtn) nextBtn.disabled = rail.scrollLeft >= ms - 4;
  }

  prevBtn?.addEventListener("click", () => rail.scrollBy({ left: -rail.clientWidth * 0.9, behavior: "smooth" }));
  nextBtn?.addEventListener("click", () => rail.scrollBy({ left: rail.clientWidth * 0.9, behavior: "smooth" }));
  rail.addEventListener("scroll", updateState, { passive: true });
  window.addEventListener("resize", buildDots);

  buildDots();
}

/* ============================================================
   CARRUSEL DE IMÁGENES — sección Inicio
   Usa las fotos que ya existen en el catálogo, rotando
   automáticamente con una transición suave (crossfade).
   Indicador escalable: contador "01 / N" + barra de progreso +
   flechas — sin importar cuántos perfumes haya en el catálogo,
   nunca genera una fila de puntos.
   ============================================================ */
function initHeroCarousel(){
  const outer = $("#heroCarousel");
  const wrap = $("#heroCarouselSlides");
  const counterEl = $("#heroCarouselCounter");
  const fillEl = $("#heroCarouselProgressFill");
  const prevBtn = $("#heroCarouselPrev");
  const nextBtn = $("#heroCarouselNext");
  if (!outer || !wrap) return;

  const images = PRODUCTS.filter(p => p.image).map(p => ({ src: p.image, alt: p.name }));
  if (!images.length) return;

  wrap.innerHTML = images.map((img, i) =>
    `<img class="hero-carousel-slide ${i === 0 ? "active" : ""}" src="${img.src}" alt="${img.alt}" loading="${i === 0 ? "eager" : "lazy"}">`
  ).join("");

  const slides = Array.from(wrap.children);
  const total = slides.length;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const DWELL = 4800;
  let idx = 0;
  let timer;

  function pad(n){ return String(n).padStart(2, "0"); }

  function updateCounter(){
    if (counterEl) counterEl.textContent = `${pad(idx + 1)} / ${pad(total)}`;
  }

  function runProgress(){
    if (!fillEl || reduceMotion) return;
    fillEl.style.transition = "none";
    fillEl.style.width = "0%";
    void fillEl.offsetWidth; // fuerza reflow para reiniciar la transición
    fillEl.style.transition = `width ${DWELL}ms linear`;
    fillEl.style.width = "100%";
  }

  function goTo(i){
    slides[idx]?.classList.remove("active");
    idx = (i + total) % total;
    slides[idx]?.classList.add("active");
    updateCounter();
    runProgress();
  }

  function startAuto(){
    if (reduceMotion || total < 2) return;
    clearInterval(timer);
    timer = setInterval(() => goTo(idx + 1), DWELL);
  }

  if (total < 2){
    prevBtn?.setAttribute("disabled", "");
    nextBtn?.setAttribute("disabled", "");
  } else {
    prevBtn?.addEventListener("click", () => { goTo(idx - 1); startAuto(); });
    nextBtn?.addEventListener("click", () => { goTo(idx + 1); startAuto(); });
  }

  outer.addEventListener("mouseenter", () => clearInterval(timer));
  outer.addEventListener("mouseleave", startAuto);

  updateCounter();
  runProgress();
  startAuto();
}

/* ============================================================
   TOAST
   ============================================================ */
let toastTimer;
function showToast(text){
  const toast = $("#toast");
  $("#toastText").textContent = text;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

/* ============================================================
   MOBILE NAV / SEARCH
   ============================================================ */
function initNav(){
  // con el menú abierto la página de atrás no debe moverse
  function abrirMenu(){
    $("#mobileNav").classList.add("open");
    document.documentElement.style.overflow = "hidden";
    document.body.style.overflow = "hidden";
  }
  function cerrarMenu(){
    $("#mobileNav").classList.remove("open");
    document.documentElement.style.overflow = "";
    document.body.style.overflow = "";
  }
  $("#navToggle").addEventListener("click", abrirMenu);
  $("#navClose").addEventListener("click", cerrarMenu);
  $$("#mobileNav a").forEach(a => a.addEventListener("click", cerrarMenu));

  $("#searchToggle").addEventListener("click", () => {
    $("#searchWrap").classList.toggle("open");
    if ($("#searchWrap").classList.contains("open")) $("#searchInput").focus();
  });
  // en el inicio filtra el catálogo; en otras páginas lleva al inicio con la búsqueda
  function buscar(texto){
    if (!$("#catalogSearch")){
      location.href = "/?q=" + encodeURIComponent(texto) + "#decants";
      return;
    }
    $("#catalogSearch").value = texto;
    $("#mobileNav").classList.remove("open");
    document.getElementById("decants").scrollIntoView({ behavior: "smooth" });
    applyFilters();
  }
  $("#searchInput").addEventListener("keydown", e => {
    if (e.key === "Enter") buscar($("#searchInput").value);
  });
  $("#mobileSearchInput").addEventListener("keydown", e => {
    if (e.key === "Enter") buscar($("#mobileSearchInput").value);
  });
}

/* ============================================================
   REVEAL ON SCROLL
   ============================================================ */
function initReveal(){
  const els = $$(".reveal");
  const obs = new IntersectionObserver(entries => {
    entries.forEach(e => {
      if (e.isIntersecting){
        e.target.classList.add("is-visible");
        obs.unobserve(e.target);
      }
    });
  }, { threshold: 0.15 });
  els.forEach(el => obs.observe(el));
}

/* ============================================================
   INIT
   ============================================================ */
function initWhatsappLinks(){
  const generalMsg = "Hola, quiero conocer más sobre las fragancias de Noir.";
  $("#headerWhatsapp").href = waLink(generalMsg);
  $("#fabWhatsapp").href = waLink(generalMsg);
  if ($("#contactWhatsappBtn")){
    $("#contactWhatsappBtn").href = waLink(generalMsg);
    $("#contactWhatsappText").textContent = "+" + WHATSAPP_NUMBER.replace(/(\d{2})(\d{3})(\d{3})(\d{4})/, "$1 $2 $3 $4");
  }
}

function init(){
  populateFilters();
  renderTicker();
  renderBestsellers();
  renderCatalog(PRODUCTS);
  renderCart();
  initWhatsappLinks();
  initNav();
  initReveal();
  initCarousel();
  initHeroCarousel();

  const busquedaUrl = new URLSearchParams(location.search).get("q");
  if (busquedaUrl){
    $("#catalogSearch").value = busquedaUrl;
    applyFilters();
  }

  attachAllCardEvents(bestsellerRail);
  attachAllCardEvents(catalogGrid);

  // Filters
  ["filterBrand","filterGender","filterFamily","filterPrice","filterSort"].forEach(id => {
    $("#" + id).addEventListener("change", applyFilters);
  });
  $("#catalogSearch").addEventListener("input", applyFilters);
  $("#filterBestseller").addEventListener("click", (e) => {
    bestsellerOnly = !bestsellerOnly;
    e.target.classList.toggle("active", bestsellerOnly);
    applyFilters();
  });
  $("#filterFavoritos").addEventListener("click", (e) => {
    favoritosOnly = !favoritosOnly;
    e.currentTarget.classList.toggle("active", favoritosOnly);
    applyFilters();
  });
  $("#filterStock").addEventListener("click", (e) => {
    stockOnly = !stockOnly;
    e.target.classList.toggle("active", stockOnly);
    applyFilters();
  });

  // Cart drawer
  $("#cartToggle").addEventListener("click", openCart);
  $("#cartClose").addEventListener("click", closeCart);

  // Cuenta / login
  $("#accountToggle").addEventListener("click", () => { location.href = "/cuenta"; });

  $("#overlay").addEventListener("click", closeCart);
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeCart(); });

  // Antes de abrir WhatsApp con el carrito, avisa si piden más decants de los que salen de un frasco
  $("#cartWhatsappBtn").addEventListener("click", (e) => {
    const aviso = avisoDecants();
    if (aviso && !confirm(aviso)) e.preventDefault();
  });

  // Contact form (demo only — no backend)
  $("#contactForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const name = $("#cfName").value;
    const msg = $("#cfMsg").value;
    const waMsg = `Hola, soy ${name}. ${msg}`;
    window.open(waLink(waMsg), "_blank");
    e.target.reset();
  });
}

// Entrada animada: espera a que el catálogo cargue (y a que se alcance a ver la marca) antes de abrir la tienda
const introInicio = Date.now();
let introTerminada = false;
function terminarIntro(){
  const html = document.documentElement;
  if (introTerminada || !html.classList.contains("con-intro")) return;
  introTerminada = true;
  const falta = Math.max(1300 - (Date.now() - introInicio), 0);
  setTimeout(() => {
    try { sessionStorage.setItem("noir_intro", "1"); } catch (e) {}
    const intro = $("#intro");
    intro.classList.add("sale");
    html.classList.add("intro-fin"); // aquí arranca la entrada del texto principal
    setTimeout(() => { html.classList.remove("con-intro"); intro.remove(); }, 800);
  }, falta);
}

// Línea dorada arriba que avanza con el scroll; el header se afina al bajar
function initProgresoScroll(){
  const barra = $("#progresoScroll");
  const cabecera = $(".site-header");
  if (!barra) return;
  let esperando = false;
  function actualizar(){
    esperando = false;
    const alto = document.documentElement.scrollHeight - innerHeight;
    barra.style.transform = "scaleX(" + (alto > 0 ? Math.min(scrollY / alto, 1) : 0) + ")";
    if (cabecera) cabecera.classList.toggle("scrolled", scrollY > 24);
  }
  addEventListener("scroll", () => {
    if (!esperando) { esperando = true; requestAnimationFrame(actualizar); }
  }, { passive: true });
  actualizar();
}

document.addEventListener("DOMContentLoaded", () => {
  initProgresoScroll();
  setTimeout(terminarIntro, 4000); // por si algo tarda demasiado, la tienda se abre igual
  Promise.all([
    fetch("/api/perfumes").then(res => res.json()),
    fetch("/api/promos").then(res => res.json()).catch(() => [])
  ])
    .then(([datos, promos]) => {
      PRODUCTS = datos;
      PROMOS = promos;
      cargarCarrito();
      if (document.body.dataset.pagina === "perfume") initPaginaPerfume();
      else init();
      terminarIntro();
    })
    .catch(() => {
      terminarIntro();
      if (!catalogGrid) return;
      catalogGrid.innerHTML = '<p class="empty-state">No se pudo cargar el catálogo. Revisa que la base de datos esté encendida</p>';
    });
});