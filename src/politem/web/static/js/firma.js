(function () {
  "use strict";
  var c = document.getElementById("lienzo"), ctx = c.getContext("2d"), dibujando = false, trazos = 0;
  ctx.lineWidth = 3; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = "#111";
  function pos(e) { var r = c.getBoundingClientRect(); return { x: (e.clientX - r.left) * c.width / r.width, y: (e.clientY - r.top) * c.height / r.height }; }
  c.addEventListener("pointerdown", function (e) { dibujando = true; c.setPointerCapture(e.pointerId); var p = pos(e); ctx.beginPath(); ctx.moveTo(p.x, p.y); });
  c.addEventListener("pointermove", function (e) { if (!dibujando) return; var p = pos(e); ctx.lineTo(p.x, p.y); ctx.stroke(); trazos++; });
  ["pointerup", "pointercancel"].forEach(function (n) { c.addEventListener(n, function () { dibujando = false; }); });
  document.getElementById("limpiar").addEventListener("click", function () { ctx.clearRect(0, 0, c.width, c.height); trazos = 0; });
  document.getElementById("form-firma").addEventListener("submit", function (e) {
    if (trazos < 8) { e.preventDefault(); alert("Dibuje su firma en el recuadro."); return; }
    // Fondo blanco para que el PNG sea legible por el revisor
    var t = document.createElement("canvas"); t.width = c.width; t.height = c.height;
    var tc = t.getContext("2d"); tc.fillStyle = "#fff"; tc.fillRect(0, 0, t.width, t.height); tc.drawImage(c, 0, 0);
    document.getElementById("trazo_b64").value = t.toDataURL("image/png");
  });
})();
