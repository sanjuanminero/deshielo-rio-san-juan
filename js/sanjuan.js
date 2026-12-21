/* Visor del deshielo 2026 · río San Juan aguas abajo de Ullum (Ignacio de la Roza → Encón) · DAMS S.R.L. */
"use strict";

const HC = ["#f4de29", "#fa9e0f", "#ed540a", "#d1190a", "#8c0519", "#40001f"];
const HT = ["H1 · seguro para personas, vehículos y edificios", "H2 · inseguro para vehículos chicos", "H3 · inseguro para vehículos, niños y mayores",
            "H4 · inseguro para todas las personas y vehículos", "H5 · inseguro para todos; edificios con diseño especial", "H6 · cualquier edificio puede fallar"];
const CLS = [[0.3, "#f4de29", "Menos de 30 cm"], [1, "#fa9e0f", "De 30 cm a 1 m"], [99, "#d1190a", "Más de 1 m"]];
const E = { q: null, tab: "impacto", zona: null, capa: "prof", fecha: "20261215", cort: null, R: null, opac: .85 };
const $ = (s, r = document) => r.querySelector(s);
const fmt = (v, d = 1) => v == null ? "–" : Number(v).toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
const fFecha = f => `${f.slice(6)}/${f.slice(4, 6)}/${f.slice(0, 4)}`;
const fCorta = f => `${+f.slice(6)}/${+f.slice(4, 6)}`;
const cache = {};
const traer = u => cache[u] || (cache[u] = fetch(u).then(r => { if (!r.ok) throw new Error(u); return r.json(); }));
const claseH = h => CLS.findIndex(c => h <= c[0]);

/* ------------------------------------------------------------------ mapa */
const mapa = L.map("mapa", { zoomControl: true, preferCanvas: true, minZoom: 8, maxZoom: 18 });
const esri = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
  { maxZoom: 19, attribution: "Imagen: Esri, Maxar, Earthstar Geographics" }).addTo(mapa);
// versión del visor (el ?v= del script): va en la URL de las teselas para que el navegador no mezcle teselas guardadas de una versión anterior
const VER = ((document.currentScript && document.currentScript.src.match(/[?&]v=(\d+)/)) || [])[1] || "0";
const osm = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" });
const nombres = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
  { maxZoom: 19, pane: "overlayPane", opacity: .85 });
mapa.createPane("s2fondo"); mapa.getPane("s2fondo").style.zIndex = 250;
const s2_1512 = L.tileLayer("teselas/sj_color_20261215/{z}/{x}/{y}.png?v=" + VER, { minNativeZoom: 9, maxNativeZoom: 14, maxZoom: 18, pane: "s2fondo",
  errorTileUrl: "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==" });
mapa.attributionControl.addAttribution("Modelación © DAMS S.R.L. · Sentinel-2: Copernicus (ESA) · vías y edificios © OpenStreetMap");
L.control.scale({ imperial: false }).addTo(mapa);
["raster", "izq", "der", "vector", "puntos"].forEach((p, k) => { mapa.createPane(p); mapa.getPane(p).style.zIndex = 380 + k * 10; });
const R_PUNTOS = L.svg({ pane: "puntos" });   // en SVG: un lienzo encima de otro tapa los clics del de abajo
const teselas = (capa, o = {}) => L.tileLayer(`teselas/${capa}/{z}/{x}/{y}.png?v=${VER}`, Object.assign({ minNativeZoom: 9, maxNativeZoom: 14, maxZoom: 18, pane: "raster", opacity: .85,
  errorTileUrl: "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==" }, o));
const G = { raster: null, modelo: L.layerGroup().addTo(mapa), vias: L.layerGroup().addTo(mapa), sat: L.layerGroup().addTo(mapa), ref: L.layerGroup().addTo(mapa), hitos: L.layerGroup().addTo(mapa), izq: null, der: null };
L.control.layers({ "Imagen satelital (Esri)": esri, "Mapa (OpenStreetMap)": osm },
  { "Modelación": G.modelo, "Agua observada (Sentinel-2)": G.sat, "Puntos de referencia": G.hitos, "Sentinel-2 del 15/12/2026": s2_1512,
    "Sentinel-2 infrarrojo 17/12 (agua en azul)": L.tileLayer("teselas/sj_s2_20261217/{z}/{x}/{y}.png?v=" + VER, { minNativeZoom: 9, maxNativeZoom: 14, maxZoom: 18, pane: "s2fondo",
      errorTileUrl: "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==" }), "Nombres de lugares": nombres }, { position: "topright" }).addTo(mapa);
function ponerRaster(capas, opac) {
  G.modelo.clearLayers();
  const c = (Array.isArray(capas) ? capas : [capas]).filter(Boolean);
  c.forEach(x => teselas(x, { opacity: opac ?? .85 }).addTo(G.modelo));
  G.raster = c.length ? G.modelo : null;
}

/* ------------------------------------------------------------------ cortina */
const cortina = $("#cortina"), rango = $("#cortina-rango");
function recortar() {
  if (cortina.hidden) return;
  const tam = mapa.getSize(), x = tam.x * rango.value / 100;
  const nw = mapa.containerPointToLayerPoint([0, 0]), se = mapa.containerPointToLayerPoint(tam), cx = nw.x + x;
  mapa.getPane("izq").style.clip = `rect(${nw.y}px, ${cx}px, ${se.y}px, ${nw.x}px)`;
  mapa.getPane("der").style.clip = `rect(${nw.y}px, ${se.x}px, ${se.y}px, ${cx}px)`;
  $(".cortina-linea").style.left = x + "px";
}
rango.addEventListener("input", recortar); mapa.on("move zoom resize", recortar);
function ponerCortina(izq, der, tIzq, tDer) {
  [G.izq, G.der].forEach(l => l && mapa.removeLayer(l)); G.izq = G.der = null;
  if (!izq) { cortina.hidden = true; ["izq", "der"].forEach(p => mapa.getPane(p).style.clip = ""); return; }
  G.izq = izq.addTo(mapa); G.der = der.addTo(mapa);
  $("#cortina-izq").textContent = "◀ " + tIzq; $("#cortina-der").textContent = tDer + " ▶";
  cortina.hidden = false; recortar();
}

/* ------------------------------------------------------------------ capas vectoriales */
async function vias(q) {
  G.vias.clearLayers();
  const gj = await traer(`datos/sj_vias_${q}.geojson`).catch(() => null); if (!gj) return;
  L.geoJSON(gj, { pane: "vector", style: f => ({ color: CLS[claseH(f.properties.h)][1], weight: 4.5, opacity: 1, lineCap: "round" }),
    onEachFeature: (f, l) => { const p = f.properties;
      l.bindPopup(`<b>${p.via}</b>${p.lugar ? " · " + p.lugar : ""}<br>${fmt(p.m_agua, 0)} m con agua · hasta ${fmt(p.h_max, 2)} m de profundidad${p.peligro ? " · H" + p.peligro : ""}<br><span class="nota">${q} m³/s sostenidos (Iber, malla de 20 m) · progresiva km ${fmt(p.pk, 1)}</span>`); } }).addTo(G.vias);
}
async function aguaSat(fecha, estilo) {
  G.sat.clearLayers(); if (!fecha) return;
  const gj = await traer(`datos/sj_agua_${fecha}.geojson`);
  const st = Object.assign({ color: "#00e5ff", weight: 1.2, fillColor: "#00c8ff", fillOpacity: .35 }, estilo || {});
  L.geoJSON(gj, { pane: "vector", interactive: false, style: f => f.properties.hilo ? { color: st.color, weight: 2, opacity: .95, dashArray: "3 5", lineCap: "round" } : st }).addTo(G.sat);
}
// radar Sentinel-1: tramos de 1 km del cauce con señal de agua (fuerte / débil), sobre la imagen Sentinel-2 del 17/12 en falso color
async function radar(fecha) {
  G.sat.clearLayers(); await aguaSat("20261217", { fillOpacity: 0, color: "#00e5ff", weight: 1, opacity: .7 });
  const gj = await traer(`datos/sj_radar_${fecha}.geojson`);
  L.geoJSON(gj, { pane: "vector", interactive: false, style: f => f.properties.senal === "fuerte" ? { color: "#ff9f1c", weight: 7, opacity: .9, lineCap: "butt" }
    : { color: "#ff9f1c", weight: 5, opacity: .85, dashArray: "6 6", lineCap: "butt" } }).addTo(G.sat);
  leyenda([`<h4>Radar Sentinel-1 · ${fCorta(fecha)}</h4><div class="it"><span class="sw" style="height:0;border-top:5px solid #ff9f1c;background:none"></span>Cauce con agua (señal fuerte, por km)</div>
    <div class="it"><span class="sw" style="height:0;border-top:4px dashed #ff9f1c;background:none"></span>Señal débil: probable punta del frente</div>
    <div class="it"><span class="sw" style="border:1.5px solid #00e5ff"></span>Agua vista por Sentinel-2 el 17/12 (fondo: esa imagen en falso color)</div>`]);
}
const fSat = f => (E.R.satelite.fechas.find(x => x.fecha === f) || {});
const L_HILO = c => `<div class="it"><span class="sw" style="height:0;border-top:2px dashed ${c};background:none"></span>Hilo de agua más angosto que el píxel (10 m), inferido entre manchas</div>`;
async function referencias() {
  const R = E.R;
  const eje = await traer("datos/sj_eje.geojson");
  L.geoJSON(eje, { pane: "vector", interactive: false, style: { color: "#ffffff", weight: 1, opacity: .45, dashArray: "2 4" } }).addTo(G.ref);
  const pk = await traer("datos/sj_km.geojson");
  L.geoJSON(pk, { pane: "puntos", pointToLayer: (f, ll) => L.circleMarker(ll, { pane: "puntos", renderer: R_PUNTOS, radius: 2.2, color: "#fff", weight: 1, fillColor: "#10203a", fillOpacity: 1, interactive: false })
    .bindTooltip("km " + f.properties.km, { permanent: true, className: "km-mapa", direction: "right", offset: [4, 0] }) }).addTo(G.ref);
  const hi = await traer("datos/sj_hitos.geojson");
  L.geoJSON(hi, { pane: "puntos", pointToLayer: (f, ll) => L.circleMarker(ll, { pane: "puntos", renderer: R_PUNTOS, radius: 5, color: "#10203a", weight: 1.5, fillColor: "#f3c323", fillOpacity: 1 })
    .bindTooltip(f.properties.nombre, { permanent: true, className: "rotulo-mapa hito", direction: "right", offset: [6, 0] }),
    onEachFeature: (f, l) => globoPunto(l, f.properties.nombre, popupHito) }).addTo(G.hitos);
  const verKm = () => { const z = mapa.getZoom(); [G.ref, G.hitos].forEach(gr => gr.eachLayer(g => g.eachLayer && g.eachLayer(m => { if (m.getTooltip && m.getTooltip()?.options.permanent) { const t = m.getTooltip(); (z >= (t.options.className.includes("hito") ? 11 : 12)) ? m.openTooltip() : m.closeTooltip(); } }))); };
  mapa.on("zoomend", verKm); verKm();
}
function popupHito(nom) {
  const R = E.R, h = R.hitos.find(x => x.nombre === nom);
  const filas = R.Q.map(q => { const c = (R.escenarios[q].hitos || {})[nom]; return `<tr${q === E.q ? ' class="sel"' : ""}><td>${q}</td><td class="n">${c && c.h > 0.05 ? fmt(c.h, 2) + " m" : "seco"}</td><td class="n">${c && c.h > 0.05 ? fmt(c.v, 1) : "–"}</td><td class="n">${c && c.peligro ? "H" + c.peligro : "–"}</td><td class="n">${c && c.llegada_h != null ? fmt(c.llegada_h / 24, 1) + " d" : "–"}</td></tr>`; }).join("");
  return `<b>${nom}</b><br><span class="nota">Progresiva km ${fmt(h.pk, 1)} · ${h.tipo}</span>${graficoAforo(nom)}${h.llegada ? `${esAforo(nom) ? "<h5>Según el modelo</h5>" : ""}<table><tr><th>m³/s</th><th class="n">prof.</th><th class="n">m/s</th><th class="n">peligro</th><th class="n">llega</th></tr>${filas}</table><p class="nota">Profundidad en el cauce junto al punto (P90 a ±200 m del eje). «Llega»: días desde que empieza a correr ese caudal.</p>` : '<p class="nota">El modelo empieza 3 km aguas abajo de este punto.</p>'}`;
}

/* ------------------------------------------------------------------ leyenda */
function leyenda(b) { b = b.concat([L_REF]); $("#leyenda").innerHTML = b.filter(Boolean).map(x => `<div class="bloque">${x}</div>`).join(""); }
const L_PROF = `<h4>Profundidad del agua</h4><div class="grad" style="background:linear-gradient(90deg,#cfeeff,#7ccaf5 12%,#2b8fd6 24%,#0b4fa8 48%,#061f5c)"></div><div class="escala"><span>5 cm</span><span>0,6</span><span>1,2</span><span>2,5 m</span></div>`;
const L_PELI = `<h4>Peligrosidad (ARR 2019)</h4>` + HC.map((c, k) => `<div class="it"><span class="sw" style="background:${c}"></span>${HT[k]}</div>`).join("");
const L_VIAS = `<h4>Vías con agua encima</h4>` + CLS.map(([, c, t]) => `<div class="it"><span class="sw linea" style="background:${c}"></span>${t}</div>`).join("") ;
const L_REF = `<h4>Puntos de referencia</h4><div class="it"><span class="sw" style="background:#f3c323;border:1.5px solid #10203a;border-radius:50%;width:11px"></span>Puentes, diques y pueblos sobre el río: tocá uno para ver cuánta agua tiene con cada caudal. En Ignacio de la Roza, lo que se largó en los últimos 20 días</div><div class="it"><span class="sw" style="background:#10203a;border:1px solid #fff;border-radius:50%;width:7px"></span>Kilómetro del río desde la presa de Ullum</div>`;
const L_SAT = f => `<h4>Agua vista por Sentinel-2</h4><div class="it"><span class="sw" style="background:rgba(0,200,255,.45);border:1px solid #00e5ff"></span>${fFecha(f)} · ${fSat(f).q_rio || ""}</div>${L_HILO("#00e5ff")}`;

/* ------------------------------------------------------------------ selector de caudal */
function chips() {
  const R = E.R;
  $("#chips-caudal").innerHTML = R.Q.map(q => `<button class="chip${q === E.q ? " activa" : ""}" data-q="${q}">${q}<small>m³/s · ${R.q_nota[q]}</small></button>`).join("");
  $("#compone").innerHTML = R.compone;
  $("#chips-caudal").querySelectorAll(".chip").forEach(b => b.onclick = () => { E.q = b.dataset.q; chips(); render(); });
}

/* ------------------------------------------------------------------ Impacto */
const cifras = a => `<div class="cifras">${a.map(([v, t, al]) => `<div class="cifra${al ? " alerta" : ""}"><b>${v}</b><span>${t}</span></div>`).join("")}</div>`;
function barrasQ(fn, u, d = 1) {
  const R = E.R, mx = Math.max(...R.Q.map(fn)) || 1;
  return `<div class="barras">${R.Q.map(qq => { const v = fn(qq); return `<div class="bfila"><span>${qq} m³/s</span><span class="bcaja"><span class="b" style="width:${100 * v / mx}%;background:${qq === E.q ? "#f3c323" : "#4f6a96"}"></span></span><span class="v">${fmt(v, d)} ${u}</span></div>`; }).join("")}</div>`;
}
function hojaImpacto() {
  const R = E.R, q = E.q, Q = R.Q, e = R.escenarios[q];
  const tarjeta = (z, cuerpo, detalle) => `<div class="tarjeta${E.zona === z ? " abierta" : ""}" data-zona="${z}">${cuerpo}<div class="detalle">${detalle}</div></div>`;
  const cifras = a => `<div class="cifras">${a.map(([v, t, al]) => `<div class="cifra${al ? " alerta" : ""}"><b>${v}</b><span>${t}</span></div>`).join("")}</div>`;
  const barrasQ = (fn, u, d = 1) => `<div class="barras">${Q.map(qq => { const v = fn(qq) || 0, mx = Math.max(...Q.map(x => fn(x) || 0)) || 1; return `<div class="bfila"><span>${qq} m³/s</span><span class="bcaja"><span class="b" style="width:${100 * v / mx}%;background:${qq === q ? "#f3c323" : "#4f6a96"}"></span></span><span class="v">${fmt(v, d)} ${u}</span></div>`; }).join("")}</div>`;
  let h = "";
  R.zonas.forEach(z => {
    const d = e.zonas[z.id], ok = d && d.alcanza;
    const cr = ok ? d.cruces.filter(c => c.h > 0.05).sort((x, y) => y.h - x.h)[0] : null;
    const km = `Km ${fmt(z.pk[0], z.pk[0] % 1 ? 1 : 0)} a ${z.pk[1]}`;
    const cab = `<div class="cab"><b>${z.nombre}</b><span>${km}</span></div>`;
    const cuerpo = ok ? cifras([
        [fmt(d.area_km2, 1) + " km²", "con agua en el tramo"],
        [fmt(d.vias_km, 2) + " km", "de calles y caminos con agua", d.vias_km > 0],
        cr ? [fmt(cr.h, 1) + " m", (/^Cruce /.test(cr.nombre) ? "de agua en el cruce " + cr.nombre.slice(6) : "de profundidad en " + cr.nombre.replace(/^Puente /, "el puente ")), cr.h > 0.3] : ["seco", "en puentes y cruces"]])
      : cifras([["–", `con ${q} m³/s el agua no llega a este tramo${e.frente_max_km > z.pk[0] ? "; podría llegar si el lecho absorbe menos" : ""}`]]);
    const vias = ok && d.vias.length ? `<table><tr><th>Calle o camino</th><th class="n">m con agua</th><th class="n">prof. máx.</th></tr>${d.vias.map(([n, m, hh]) => `<tr><td>${n}</td><td class="n">${fmt(m, 0)}</td><td class="n">${fmt(hh, 2)} m</td></tr>`).join("")}</table>` : '<p class="nota">Ninguna calle con agua encima.</p>';
    const det = `
      <h3>Puentes y cruces con ${q} m³/s</h3><table><tr><th>Lugar</th><th class="n">profundidad</th></tr>${(d ? d.cruces : []).map(c => `<tr><td>${c.nombre}</td><td class="n">${c.h > 0.05 ? fmt(c.h, 1) + " m" : "seco"}</td></tr>`).join("")}</table>
      ${ok ? `<h3>Calles y caminos con agua</h3>${vias}` : ""}
      <h3>Superficie con agua según el caudal</h3>${barrasQ(qq => (R.escenarios[qq].zonas[z.id] || {}).area_km2, "km²")}`;
    h += tarjeta(z.id, cab + cuerpo, det);
  });
  h += `<h2>Todo el tramo</h2><table><tr><th></th>${Q.map(qq => `<th class="n">${qq}</th>`).join("")}</tr>
     <tr><td>Hasta dónde llega (km)</td>${Q.map(qq => `<td class="n">${fmt(R.escenarios[qq].frente_km, 0)}</td>`).join("")}</tr>
     <tr><td>… si el lecho absorbe menos (km)</td>${Q.map(qq => `<td class="n">${fmt(R.escenarios[qq].frente_max_km, 0)}</td>`).join("")}</tr>
     <tr><td>Superficie con agua (km²)</td>${Q.map(qq => `<td class="n">${fmt(R.escenarios[qq].area_km2, 1)}</td>`).join("")}</tr>
     <tr><td>… con más de 30 cm</td>${Q.map(qq => `<td class="n">${fmt(R.escenarios[qq].area_30_km2, 1)}</td>`).join("")}</tr>
     <tr><td>Calles y caminos con agua (km)</td>${Q.map(qq => `<td class="n">${fmt(R.escenarios[qq].vias_km_agua, 1)}</td>`).join("")}</tr></table>
     <p class="nota">Calles y caminos de OpenStreetMap. Hasta dónde llega depende de cuánta agua absorbe el lecho: los dos valores salen de la calibración (Método).</p>`;
  $("#tab-impacto").innerHTML = h;
  $("#tab-impacto").querySelectorAll(".tarjeta").forEach(t => t.onclick = () => { if (E.zona === t.dataset.zona) return; E.zona = t.dataset.zona; hojaImpacto(); irZona(); });
}
function irZona() {
  const z = E.R.zonas.find(x => x.id === E.zona); if (!z) return;
  mapa.flyToBounds([[z.bbox[0], z.bbox[1]], [z.bbox[2], z.bbox[3]]], { duration: 1.2, padding: [20, 20] });
}

/* ------------------------------------------------------------------ Escenarios */
function hojaEscenarios() {
  const R = E.R, q = E.q, e = R.escenarios[q], hr = R.hecras;
  let h = `<h3>Capa</h3><div class="botones">${[["prof", "Profundidad · Iber"], ["peli", "Peligrosidad"]].concat(hr ? [["hecras", `Profundidad · HEC-RAS (${hr.q})`]] : []).map(([k, t]) => `<button class="boton${E.capa === k ? " activa" : ""}" data-capa="${k}">${t}</button>`).join("")}</div>
    <h3>Los escenarios</h3><table><tr><th>m³/s</th><th>Qué representa</th></tr>${R.Q.map(qq => `<tr${qq === q ? ' class="sel"' : ""}><td>${qq}</td><td>${R.q_desc[qq]}</td></tr>`).join("")}</table>
    <h3>Con ${q} m³/s</h3><table>
      <tr><td>Hasta dónde llega el agua</td><td class="n">km ${fmt(e.frente_km, 1)} · ${e.frente_lugar || "–"}</td></tr>
      <tr><td>Si el lecho absorbe menos</td><td class="n">hasta el km ${fmt(e.frente_max_km, 0)}</td></tr>
      <tr><td>Tiempo simulado</td><td class="n">${fmt(e.horas / 24, 0)} días</td></tr>
      <tr><td>Superficie con agua</td><td class="n">${fmt(e.area_km2, 1)} km² (${fmt(e.area_30_km2, 1)} con más de 30 cm)</td></tr></table>
    <h3>Peligrosidad (km²)</h3><div class="barras">${["H1", "H2", "H3", "H4", "H5", "H6"].map((k, i) => { const v = e.peligro_km2[k], mx = Math.max(...Object.values(e.peligro_km2)) || 1; return `<div class="bfila"><span>${k}</span><span class="bcaja"><span class="b" style="width:${100 * v / mx}%;background:${HC[i]}"></span></span><span class="v">${fmt(v, 2)}</span></div>`; }).join("")}</div>
    <h3>Cuándo llega el agua (días)</h3><table><tr><th>Lugar</th>${R.Q.map(qq => `<th class="n">${qq}</th>`).join("")}</tr>${R.hitos.filter(x => x.llegada).map(x => `<tr><td>${x.nombre}</td>${R.Q.map(qq => { const c = (R.escenarios[qq].hitos || {})[x.nombre]; return `<td class="n">${c && c.llegada_h != null ? fmt(c.llegada_h / 24, 1) : "–"}</td>`; }).join("")}</tr>`).join("")}</table>
    <p class="nota">Días desde que empieza a correr el caudal al río con el lecho seco. «–»: el agua no llega en el tiempo simulado; con lecho ya mojado el frente avanza más rápido.</p>`;
  if (hr) h += `<h3>Iber contra HEC-RAS (${hr.q} m³/s, ${hr.tramo})</h3><table><tr><td>Superficie con agua</td><td class="n">Iber ${fmt(hr.iber_km2, 1)} · HEC-RAS ${fmt(hr.area_km2, 1)} km²</td></tr>
      <tr><td>Coincidencia de las manchas</td><td class="n">${fmt(100 * hr.jaccard, 0)} %</td></tr><tr><td>Diferencia de profundidad (mediana)</td><td class="n">${fmt(hr.dh_mediana_m, 2)} m</td></tr></table><p class="nota">${hr.nota}</p>`;
  h += `<div class="control"><label>Transparencia</label><input type="range" min="20" max="100" value="${E.opac * 100}" id="opac"></div>`;
  $("#tab-escenarios").innerHTML = h;
  $("#tab-escenarios").querySelectorAll("[data-capa]").forEach(b => b.onclick = () => { E.capa = b.dataset.capa; render(); });
  $("#opac").oninput = ev => { E.opac = ev.target.value / 100; G.raster && G.raster.eachLayer(l => l.setOpacity(E.opac)); };
}

/* ------------------------------------------------------------------ Satélite */
const T_CORT = f => `Sentinel-2 · ${fFecha(f)}`;
function hojaSatelite() {
  const R = E.R, S = R.satelite;
  let h = `<p>Sentinel-2 (10 m) en falso color: el agua se ve azul oscura o negra, la vegetación verde y la grava rosada. En celeste, el agua detectada (MNDWI). Elegí una fecha o una comparación con cortina.</p>
    <div class="botones">${S.fechas.map(f => `<button class="boton${E.fecha === f.fecha && !E.cort ? " activa" : ""}" data-f="${f.fecha}">${fCorta(f.fecha)}<small>${f.q_rio}</small></button>`).join("")}</div>
    <h3>Antes y después</h3><div class="botones">${S.cortinas.map(([a, b]) => `<button class="boton${E.cort === a + "|" + b ? " activa" : ""}" data-c="${a}|${b}">${fCorta(a)} → ${fCorta(b)}</button>`).join("")}</div>
    ${(S.radar || []).map(r => `<h3>Radar Sentinel-1 · ${fFecha(r.fecha)}, ${r.hora}</h3><div class="botones"><button class="boton${E.fecha === "r" + r.fecha ? " activa" : ""}" data-r="${r.fecha}">Ver en el mapa</button></div>
      <p>Del 18 al 20/12 estuvo nublado y Sentinel-2 no vio el río. El radar de Sentinel-1 atraviesa las nubes: el 20/12 a las ${r.hora} ve agua <b>continua hasta el km ${r.continuo_km}</b>, pasando el puente de calle Rodríguez (km 27,9)${r.sueltas_km.length ? `, y señales sueltas en el km ${r.sueltas_km.join(", ")}, que pueden ser la punta del frente` : ""}.</p>
      <p class="nota">El agua del río, poco profunda y rápida, no se ve oscura en el radar como un lago, pero sí más oscura que el mismo lecho seco: comparamos cada km del cauce con una imagen de la misma órbita del 2/11, con el río seco. Probado con el 17/12: el radar de las 20:11 pone el frente en el km ${r.valida_1712_km} y Sentinel-2 de las 11:41, en el km 20.</p>`).join("")}
    <h3>Hasta dónde llegó el agua</h3><table><tr><th>Fecha</th><th>Al río</th><th class="n">Frente</th><th class="n">Agua vista</th></tr>${S.fechas.map(f => `<tr${E.fecha === f.fecha ? ' class="sel"' : ""}><td>${fFecha(f.fecha)}</td><td>${f.q_rio}</td><td class="n">${f.frente_km ? "km " + fmt(f.frente_km, 1) : "–"}</td><td class="n">${fmt(f.agua_km2, 2)} km²</td></tr>`).join("")}${(S.radar || []).map(r => `<tr${E.fecha === "r" + r.fecha ? ' class="sel"' : ""}><td>${fFecha(r.fecha)} (radar)</td><td>más de 100 m³/s</td><td class="n">km ${r.continuo_km}</td><td class="n">–</td></tr>`).join("")}</table>
    <p>${S.texto}</p>
    <h3>Cronología de las erogaciones</h3><table>${R.erogaciones.map(x => `<tr><td>${x[0]}</td><td>${x[1]}</td></tr>`).join("")}</table>
    <p class="nota">${R.fuentes}</p>`;
  $("#tab-satelite").innerHTML = h;
  $("#tab-satelite").querySelectorAll("[data-f]").forEach(b => b.onclick = () => { E.fecha = b.dataset.f; E.cort = null; render(); irFrente(); });
  $("#tab-satelite").querySelectorAll("[data-r]").forEach(b => b.onclick = () => { E.fecha = "r" + b.dataset.r; E.cort = null; render(); irFrente(); });
  $("#tab-satelite").querySelectorAll("[data-c]").forEach(b => b.onclick = () => { E.cort = b.dataset.c; E.fecha = b.dataset.c.split("|")[1]; render(); irFrente(); });
}
function irFrente() { const b = E.R.bbox_frente; mapa.flyToBounds([[b[0], b[1]], [b[2], b[3]]], { duration: 1, padding: [10, 10] }); }

/* ------------------------------------------------------------------ Calibración */
function hojaCalibracion() {
  const R = E.R, C = R.calibracion;
  const fila = c => `<tr${c.elegida ? ' class="sel"' : ""}><td>${c.nombre}</td>${C.fechas.map(f => `<td class="n">${fmt((c.frente[f] || {}).km, 1)}</td>`).join("")}<td class="n">${fmt(c.frente_1912, 1)}</td></tr>`;
  $("#tab-calibracion").innerHTML = `
    <h3>Frente del agua: modelo contra observado (km)</h3><table><tr><th>Infiltración del lecho</th>${C.fechas.map(f => `<th class="n">${fCorta(f)}</th>`).join("")}<th class="n">19/12</th></tr>
      <tr class="obs"><td><b>Observado</b></td>${C.fechas.map(f => `<td class="n"><b>${fmt(C.obs[f], 1)}</b></td>`).join("")}<td class="n"><b>${fmt(C.rodriguez.pk_km, 1)}</b></td></tr>${C.corridas.map(fila).join("")}</table>
    <p class="nota">Elegida: infiltración del lecho de ${C.elegida.fi} mm/h. Explicación en Método.</p>
    <h3>Superficie mojada el ${fCorta(C.elegida.fecha)}</h3><table><tr><td>Agua del satélite que el modelo moja</td><td class="n">${fmt(100 * C.elegida.sat_mojada, 0)} %</td></tr><tr><td>Agua del modelo que el satélite ve</td><td class="n">${fmt(100 * C.elegida.mod_vista, 0)} %</td></tr></table>`;
}

/* ------------------------------------------------------------------ Método */
function hojaMetodo() {
  const C = E.R.calibracion;
  $("#tab-metodo").innerHTML = E.R.metodo + `<h2>Calibración con el satélite</h2><p>${C.texto}</p><p>${C.conclusion}</p>
    <p class="nota">Frente observado: Sentinel-2 (agua continua desde el ingreso, huecos de hasta 500 m) y la llegada al puente de calle Rodríguez el 19/12, informada por la prensa. ${C.nota_5dic}</p>
    <p class="nota">Con 720 m³/s el modelo mete agua por un bajo junto a la Costanera de Rivadavia: el terreno de 30 m no tiene la defensa, hay que verificarlo en el terreno.</p>`;
}

/* ------------------------------------------------------------------ dibujo */
async function render() {
  const t = E.tab, q = E.q;
  $("#selector-caudal").hidden = !["impacto", "escenarios"].includes(t);
  G.vias.clearLayers(); G.sat.clearLayers();
  if (t !== "satelite") ponerCortina(null);
  if (t === "impacto") {
    hojaImpacto(); ponerRaster("sj_prof_" + q, .8); vias(q); aguaSat(E.R.sat_impacto, { fillOpacity: 0, weight: 1.4, opacity: .9, color: "#00ffd5" });
    leyenda([L_PROF, L_VIAS, `<h4>Agua del ${fCorta(E.R.sat_impacto)} (Sentinel-2)</h4><div class="it"><span class="sw" style="border:1.5px solid #00ffd5"></span>Contorno del agua observada · última imagen sin nubes; ese día iban ${fSat(E.R.sat_impacto).q_rio} al río</div>${L_HILO("#00ffd5")}`]);
  } else if (t === "escenarios") {
    hojaEscenarios(); ponerRaster(E.capa === "hecras" ? "sj_prof_hecras" : `sj_${E.capa}_${q}`, E.opac); leyenda([E.capa === "peli" ? L_PELI : L_PROF]);
  } else if (t === "satelite") {
    hojaSatelite();
    if (E.cort) { const [a, b] = E.cort.split("|"); ponerRaster(null); ponerCortina(teselas("sj_s2_" + a, { pane: "izq", opacity: 1 }), teselas("sj_s2_" + b, { pane: "der", opacity: 1 }), T_CORT(a), T_CORT(b)); }
    if (E.fecha.startsWith("r") && !E.cort) { ponerCortina(null); ponerRaster("sj_s2_20261217", 1); radar(E.fecha.slice(1)); }
    else {
      if (!E.cort) { ponerCortina(null); ponerRaster("sj_s2_" + E.fecha, 1); }
      aguaSat(E.fecha, E.cort ? { fillOpacity: 0, color: "#00e5ff", weight: 1.3 } : null); leyenda([L_SAT(E.fecha)]);
    }
  } else if (t === "calibracion") {
    hojaCalibracion(); ponerRaster(E.R.calibracion.capa, .95); aguaSat(E.R.sat_impacto, { fillOpacity: 0, color: "#ff2d55", weight: 1.5 });
    leyenda([L_PROF, `<h4>Modelo calibrado al ${fCorta(E.R.calibracion.elegida.fecha)}</h4><div class="it"><span class="sw" style="border:1.5px solid #ff2d55"></span>Agua vista por Sentinel-2 el ${fCorta(E.R.calibracion.elegida.fecha)}</div>`]);
  } else { hojaMetodo(); ponerRaster("sj_prof_" + q, .8); leyenda([L_PROF]); }
}

/* ------------------------------------------------------------------ arranque */
document.querySelectorAll(".pestanas button").forEach(b => b.onclick = () => {
  document.querySelectorAll(".pestanas button").forEach(x => x.classList.toggle("activa", x === b));
  document.querySelectorAll(".hoja").forEach(x => x.classList.toggle("activa", x.id === "tab-" + b.dataset.tab));
  E.tab = b.dataset.tab; render();
  if (E.tab === "calibracion" || E.tab === "satelite") irFrente();
});
if (matchMedia("(max-width: 860px)").matches) $("#leyenda").classList.add("mini");
$("#leyenda").onclick = () => $("#leyenda").classList.toggle("mini");
$("#boton-panel").onclick = () => { $("#panel").classList.toggle("oculto"); setTimeout(() => mapa.invalidateSize(), 50); };

traer("datos/sj_resumen.json").then(R => {
  E.R = R; E.q = R.q_inicial;
  const b = R.bbox; mapa.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: [10, 10] });
  chips(); cargarAforos().then(referencias); render();
}).catch(err => { $("#tab-impacto").innerHTML = `<p>No se pudieron cargar los datos (${err.message}).</p>`; });
