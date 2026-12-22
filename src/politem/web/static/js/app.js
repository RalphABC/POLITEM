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
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // Enlace activo en la barra
  document.querySelectorAll(".barra nav a").forEach(function (a) {
    var h = a.getAttribute("href");
    if (h && (location.pathname === h || (h !== "/" && location.pathname.indexOf(h + "/") === 0))) a.setAttribute("aria-current", "page");
  });
  // Barra compacta al desplazar
  var barra = document.querySelector(".barra");
  if (barra) {
    var f = function () { barra.classList.toggle("compacta", window.scrollY > 12); };
    window.addEventListener("scroll", f, { passive: true }); f();
  }
  // Revelado escalonado al entrar en pantalla
  var items = document.querySelectorAll(".rev");
  if (reduce || !("IntersectionObserver" in window)) { items.forEach(function (e) { e.classList.add("visto"); }); }
  else {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("visto"); io.unobserve(en.target); } });
    }, { threshold: 0.08 });
    items.forEach(function (e, i) { e.style.transitionDelay = Math.min(i, 6) * 70 + "ms"; io.observe(e); });
  }
  // Cifras que cuentan hasta su valor
  document.querySelectorAll("[data-cuenta]").forEach(function (el) {
    var fin = parseInt(el.dataset.cuenta, 10);
    if (reduce || isNaN(fin) || fin < 2) return;
    var t0 = null, dur = 900;
    el.textContent = "0";
    function paso(ts) {
      if (t0 === null) t0 = ts;
      var p = Math.min((ts - t0) / dur, 1), e = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(fin * e).toLocaleString("es-EC");
      if (p < 1) requestAnimationFrame(paso);
    }
    requestAnimationFrame(paso);
  });
  // Los avisos se desvanecen solos
  document.querySelectorAll(".aviso-ok").forEach(function (a) {
    setTimeout(function () { a.classList.add("sale"); setTimeout(function () { a.remove(); }, 600); }, 6000);
  });
})();
if ("serviceWorker" in navigator) { navigator.serviceWorker.register("/sw.js").catch(function () {}); }
