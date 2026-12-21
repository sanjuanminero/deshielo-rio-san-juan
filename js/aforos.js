/* Histograma de los últimos 20 días en los aforos (datos/caudales.json, que arma scripts/6_caudales.py) */
"use strict";
let AFOROS = null;
const cargarAforos = () => fetch("datos/caudales.json?v=13").then(r => r.json()).then(j => { AFOROS = j; }).catch(() => {});
const esAforo = nom => !!(AFOROS && AFOROS.aforos[nom]);
function graficoAforo(nom) {
  if (!esAforo(nom)) return "";
  const A = AFOROS.aforos[nom], t0 = Date.parse(AFOROS.desde), n = Math.round((Date.parse(AFOROS.hasta) - t0) / 864e5) + 1;
  const num = v => v.toLocaleString("es-AR", { maximumFractionDigits: 0 }), dm = k => { const d = new Date(t0 + k * 864e5); return `${d.getUTCDate()}/${d.getUTCMonth() + 1}`; };
  let g = "", hayNo = false;
  if (A.serie.length) {
    const W = 300, H = 118, b = 98, x0 = 4, paso = (W - 8) / n, mx = Math.max(...A.serie.map(s => s.q2 || s.q)), y = q => b - q / mx * 78;
    const pico = A.serie.reduce((a, s) => s.q > a.q ? s : a), ult = A.serie[A.serie.length - 1], fila = {};
    A.serie.forEach(s => { fila[Math.round((Date.parse(s.f) - t0) / 864e5)] = s; });
    for (let k = 0; k < n; k++) {
      const s = fila[k], x = x0 + k * paso, w = paso - 2, cx = x + w / 2;
      if (s) {
        const txt = s.q2 ? `${num(s.q)}–${num(s.q2)}` : num(s.q); hayNo = hayNo || !s.o;
        if (s.q2) g += `<rect x="${x}" y="${y(s.q2)}" width="${w}" height="${y(s.q) - y(s.q2)}" fill="none" stroke="#d98200" stroke-dasharray="2 2"/>`;
        g += `<path d="M${x} ${b}V${y(s.q) + 3}q0 -3 3 -3h${w - 6}q3 0 3 3V${b}z" fill="${s.o ? "#3d94dc" : "#d98200"}"/>`;
        if (s === pico || s === ult) g += `<text x="${cx}" y="${y(s.q2 || s.q) - 4}" text-anchor="middle" class="av">${txt}</text>`;
      } else g += `<line x1="${x + 2}" x2="${x + w - 2}" y1="${b - 1}" y2="${b - 1}" stroke="#a9b6ca" stroke-opacity=".45"/>`;
      g += `<rect x="${x - 1}" y="8" width="${paso}" height="${b - 8}" fill="transparent" data-aforo="${dm(k)}: ${s ? (s.q2 ? num(s.q) + " a " + num(s.q2) : num(s.q)) + " m³/s · " + s.s : "sin dato publicado"}"/>`;
      if (k % 5 === 0 || k === n - 1) g += `<text x="${cx}" y="${b + 13}" text-anchor="middle" class="ae">${dm(k)}</text>`;
    }
    g = `<svg class="aforo" viewBox="0 0 ${W} ${H}" role="img" aria-label="${A.titulo} en los últimos 20 días, en m³/s"><line x1="0" x2="${W}" y1="${b}" y2="${b}" stroke="#a9b6ca" stroke-opacity=".5"/>${g}</svg>
      <div class="aforo-dato">Pasá el mouse o tocá una barra para ver el dato.</div>`;
    if (hayNo) g += `<div class="aforo-ley"><span><i style="background:#3d94dc"></i>Oficial</span><span><i style="background:#d98200"></i>No oficial o estimado</span></div>`;
  }
  const f = A.fuentes.length ? ` Fuente: ${A.fuentes.map(([t, u]) => `<a href="${u}" target="_blank" rel="noopener">${t}</a>`).join(" · ")}.` : "";
  return `<h5>${A.titulo} · últimos 20 días (m³/s)</h5>${g}<p class="nota">${A.nota}${f}</p>`;
}
["pointerover", "click"].forEach(ev => document.addEventListener(ev, e => {
  const r = e.target.closest && e.target.closest("[data-aforo]"); if (!r) return;
  const d = r.closest(".leaflet-popup-content").querySelector(".aforo-dato"); if (d) d.textContent = r.dataset.aforo;
}));
/* en los aforos el globo se abre al apoyarse; en el resto de los puntos, al tocar */
/* con un globo abierto se apagan la leyenda y, en el teléfono, los botones: si no, lo tapan */
function globoPunto(l, nom, html) {
  const caja = mapa.getContainer().parentElement;
  l.on("popupopen", () => caja.classList.add("con-globo")); l.on("popupclose", () => caja.classList.remove("con-globo"));
  const abrir = () => { if (!l.getPopup()) l.bindPopup("", { maxWidth: 340, minWidth: esAforo(nom) ? Math.min(310, mapa.getSize().x - 70) : 50, maxHeight: Math.max(220, mapa.getSize().y - 90), autoPanPaddingTopLeft: mapa.getSize().x > 460 ? [58, 10] : [8, 8], autoPanPaddingBottomRight: mapa.getSize().x > 460 ? [62, 10] : [8, 8] }); l.setPopupContent(html(nom)); if (!l.isPopupOpen()) l.openPopup(); };
  l.on("click", () => setTimeout(abrir, 0));
  if (esAforo(nom)) l.on("mouseover", abrir);
}
