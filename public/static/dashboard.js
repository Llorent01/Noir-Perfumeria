// Las cifras grandes del dashboard suben desde cero al cargar la página
(function () {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  function contar(el) {
    var texto = el.textContent.trim();
    var numero = parseInt(texto.replace(/[^0-9]/g, ""), 10);
    if (isNaN(numero) || numero === 0) return;
    var negativo = texto.indexOf("-") !== -1;
    var inicio = texto.search(/[0-9]/);
    var prefijo = texto.slice(0, inicio);
    var duracion = 900;
    var empezo = null;

    function paso(ahora) {
      if (empezo === null) empezo = ahora;
      var avance = Math.min((ahora - empezo) / duracion, 1);
      var suave = 1 - Math.pow(1 - avance, 4); // arranca rápido y frena al llegar
      var valor = Math.round(numero * suave);
      el.textContent = prefijo + valor.toLocaleString("es-CO");
      if (avance < 1) requestAnimationFrame(paso);
      else el.textContent = texto; // al final queda el texto original exacto
    }
    requestAnimationFrame(paso);
  }

  document.querySelectorAll(".kpi-value, .comp-valor, .anillo-centro strong").forEach(contar);
})();
