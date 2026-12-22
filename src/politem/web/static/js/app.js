(function () {
  "use strict";
  // Menu movil
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-toggle-nav]");
    if (t) { document.getElementById("nav").classList.toggle("abierto"); }
    var imp = e.target.closest("[data-imprimir]");
    if (imp) { window.print(); }
    // Pestanas
    var tab = e.target.closest("[data-tab]");
    if (tab) {
      document.querySelectorAll("[data-tab]").forEach(function (b) { b.setAttribute("aria-selected", b === tab ? "true" : "false"); });
      document.querySelectorAll(".panel").forEach(function (p) { p.hidden = p.id !== tab.dataset.tab; });
    }
    // Citas [CODIGO] -> evidencia (HTMX, sin eval)
    var cita = e.target.closest("a.cita");
    if (cita) {
      e.preventDefault();
      var cont = document.querySelector("[data-informe]");
      if (cont && window.htmx) {
        document.querySelectorAll("[data-tab]").forEach(function (b) { b.setAttribute("aria-selected", b.dataset.tab === "t-informe" ? "true" : "false"); });
        document.querySelectorAll(".panel").forEach(function (p) { p.hidden = p.id !== "t-informe"; });
        htmx.ajax("GET", "/informes/" + cont.dataset.informe + "/evidencia/" + encodeURIComponent(cita.dataset.cod), { target: "#evidencia-detalle", swap: "innerHTML" });
      }
    }
  });
  // Tipo de informe "consulta" muestra el campo pregunta
  var tipo = document.getElementById("tipo");
  if (tipo) {
    tipo.addEventListener("change", function () { document.getElementById("lbl-pregunta").hidden = tipo.value !== "consulta"; });
  }
  // Boton ocupado en envios largos (generacion con modelo local)
  document.addEventListener("submit", function (e) {
    var c = e.submitter && e.submitter.dataset ? e.submitter.dataset.confirmar : "";
    if (c && !window.confirm(c)) { e.preventDefault(); return; }
    var b = e.target.querySelector("button[data-ocupado]");
    if (b) { setTimeout(function () { b.disabled = true; b.textContent = b.dataset.ocupado; }, 0); }
  });
})();
if ("serviceWorker" in navigator) { navigator.serviceWorker.register("/sw.js").catch(function () {}); }
