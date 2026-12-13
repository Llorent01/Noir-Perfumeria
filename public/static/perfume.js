/* ============================================================
   NOIR — perfume.js
   Página de cada perfume (/perfume/<id>/<nombre>).
   Usa las funciones de script.js: precios, ofertas, carrito...
   ============================================================ */

const ICONO_ENTREGA = {
  ubicacion: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.2"/></svg>',
  reloj: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg>'
};

let tamanoPagina = "5";
let cantidadPagina = 1;

function initPaginaPerfume(){
  const p = byId(Number(document.body.dataset.perfumeId));

  renderCart();
  initWhatsappLinks();
  initNav();

  $("#ppFavLugar").innerHTML = favBtnHTML(p.id);
  attachFavEvents($("#ppFavLugar"));

  $("#cartToggle").addEventListener("click", openCart);
  $("#cartClose").addEventListener("click", closeCart);
  $("#accountToggle").addEventListener("click", () => { location.href = "/cuenta"; });
  $("#overlay").addEventListener("click", closeCart);
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeCart(); });
  $("#cartWhatsappBtn").addEventListener("click", (e) => {
    const aviso = avisoDecants();
    if (aviso && !confirm(aviso)) e.preventDefault();
  });

  if (!p) return;
  iniciarCompra(p);
  iniciarNotas(p);
}

/* ---------- Compra: tamaño, precio, cantidad ---------- */
function iniciarCompra(p){
  const variantes = variantList(p);
  const pedido = new URLSearchParams(location.search).get("t");
  tamanoPagina = variantes.find(v => v.size === pedido) ? pedido : (variantes[0] ? variantes[0].size : "5");
  cantidadPagina = 1;
  pintarCompra(p);
}

function pintarCompra(p, animarPrecio){
  const variantes = variantList(p);
  const hayStock = isEffectivelyInStock(p);
  const precio = priceFor(p, tamanoPagina);
  const esFrasco = tamanoPagina === "100";

  const cajas = variantes.map(v => `
    <button type="button" class="pp-tam ${v.size === tamanoPagina ? "active" : ""}" data-size="${v.size}">
      <span class="pp-tam-nombre">${v.size === "100" ? "Frasco" : "Decant"} ${mlDe(p, v.size)} ml</span>
      <span class="pp-tam-precio">${fmt(v.price)}</span>
    </button>`).join("");

  let entrega;
  if (!hayStock) entrega = `${ICONO_ENTREGA.reloj}<span><strong>Agotado por ahora</strong> Escríbenos y te avisamos cuando vuelva.</span>`;
  else if (esFrasco) entrega = `${ICONO_ENTREGA.reloj}<span><strong>Bajo encargo</strong> Lo pedimos para ti y te confirmamos el tiempo de entrega por WhatsApp.</span>`;
  else entrega = `${ICONO_ENTREGA.ubicacion}<span><strong>Disponible</strong> Entrega inmediata en Cereté.</span>`;

  $("#ppCompra").innerHTML = `
    <div class="pp-precio">
      <span class="pp-precio-valor">${fmt(precio)}</span>
      <span class="pp-precio-ml">/ ${mlDe(p, tamanoPagina)} ML</span>
    </div>
    ${ofertaHTML(p, tamanoPagina)}
    ${promoNotaHTML(p, tamanoPagina)}
    <div class="pp-etiqueta">Presentación</div>
    <div class="pp-tamanos">${cajas}</div>
    <p class="pp-entrega">${entrega}</p>
    <div class="pp-acciones">
      <div class="pp-cant" aria-label="Cantidad">
        <button type="button" id="ppMenos" aria-label="Menos">−</button>
        <span id="ppCant">${cantidadPagina}</span>
        <button type="button" id="ppMas" aria-label="Más">+</button>
      </div>
      <button type="button" class="btn btn-primary pp-add" id="ppAdd" ${hayStock ? "" : "disabled"}>
        ${hayStock ? "Añadir al carrito — " + fmt(precio * cantidadPagina) : "Agotado"}
      </button>
    </div>
    <a class="btn btn-whatsapp btn-block pp-wa" id="ppWa" target="_blank" rel="noopener">
      <img src="/static/assets/whatsapp.svg" alt="" aria-hidden="true"> ${hayStock ? "Comprar por WhatsApp" : "Avísame cuando vuelva"}
    </a>`;

  $$("#ppCompra .pp-tam").forEach(b => b.addEventListener("click", () => {
    tamanoPagina = b.dataset.size;
    pintarCompra(p, true);
  }));
  if (animarPrecio) $(".pp-precio").classList.add("cambia");
  $("#ppMenos").addEventListener("click", () => { if (cantidadPagina > 1){ cantidadPagina--; pintarCompra(p); } });
  $("#ppMas").addEventListener("click", () => { if (cantidadPagina < 20){ cantidadPagina++; pintarCompra(p); } });

  if (hayStock){
    $("#ppAdd").addEventListener("click", () => {
      addToCart(p.id, tamanoPagina, cantidadPagina);
      confirmarBoton($("#ppAdd"));
      openCart();
    });
    const presentacion = esFrasco ? `${mlDe(p, tamanoPagina)} ML (frasco completo)` : `${tamanoPagina} ML (decant)`;
    const msg = `Hola, quiero realizar este pedido:\n\nPerfume: ${p.name}\nPresentación: ${presentacion}\nCantidad: ${cantidadPagina}\nPrecio: ${fmt(precio * cantidadPagina)}`;
    $("#ppWa").href = waLink(msg);
  } else {
    $("#ppWa").href = avisameLink(p);
  }
}

/* ---------- Notas: al tocar una, otros perfumes de Noir que la tienen ---------- */
let notaAbierta = null;

function iniciarNotas(p){
  $$(".pp-piramide .nota-chip").forEach(chip => {
    chip.addEventListener("click", () => abrirNotaPagina(p, chip));
  });
}

function abrirNotaPagina(p, chip){
  const panel = $("#notaPanel");
  $$(".nota-chip.activa").forEach(c => c.classList.remove("activa"));

  // tocar la nota abierta otra vez la cierra
  if (notaAbierta === chip.dataset.k){
    notaAbierta = null;
    panel.classList.remove("open");
    return;
  }
  notaAbierta = chip.dataset.k;
  chip.classList.add("activa");

  const nombre = chip.textContent;
  const otros = PRODUCTS.filter(x => x.id !== p.id &&
    NIVELES_NOTAS_PAGINA.some(n => ((x.pyramid || {})[n] || []).some(y => y.k === chip.dataset.k)));

  const dentro = $("#notaPanelInner");
  dentro.textContent = "";
  const titulo = document.createElement("p");
  titulo.className = "nota-panel-titulo";
  titulo.textContent = otros.length ? "Otros perfumes de Noir con " + nombre : "Por ahora " + nombre + " solo está en este perfume";
  dentro.appendChild(titulo);

  if (otros.length){
    const fila = document.createElement("div");
    fila.className = "nota-mini-fila";
    otros.forEach((x, i) => {
      const a = document.createElement("a");
      a.className = "nota-mini";
      a.href = x.url;
      a.style.setProperty("--d", (i * 70) + "ms");
      const img = document.createElement("img");
      img.src = x.image;
      img.alt = "";
      img.loading = "lazy";
      const marca = document.createElement("span");
      marca.className = "nota-mini-marca";
      marca.textContent = x.brand;
      const nom = document.createElement("span");
      nom.className = "nota-mini-nombre";
      nom.textContent = x.name;
      a.append(img, marca, nom);
      fila.appendChild(a);
    });
    dentro.appendChild(fila);
  }
  panel.classList.add("open");
}

const NIVELES_NOTAS_PAGINA = ["salida", "corazon", "base"];
