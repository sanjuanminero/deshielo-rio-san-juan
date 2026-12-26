/* Río San Juan · Visor satelital (DAMS S.R.L.) */
"use strict";
const VER = ((document.currentScript.src.match(/[?&]v=(\d+)/)) || [])[1] || "0";
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"], DIA = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
const fmt = (v, d = 1) => v == null ? "–" : Number(v).toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
const fLarga = f => `${+f.slice(6)}/${+f.slice(4, 6)}/${f.slice(0, 4)}`, fCorta = f => `${+f.slice(6)}/${+f.slice(4, 6)}` + (f.slice(0, 4) === "2026" ? "" : "/" + f.slice(2, 4));
const cache = {}, traer = u => cache[u] || (cache[u] = fetch(u + "?v=" + VER).then(r => { if (!r.ok) { delete cache[u]; throw new Error(u); } return r.json(); }));
const E = { fuente: "s2", modo: "color", pasadas: { s2: [], s1: [] }, img: null, agua: "reciente", comp: false, a: null, b: null, cmodo: "cortina", tramo: "pat2", I: null };

/* ---------------------------------------------------------------- lugares para ir */
const ZONAS = [["Toda la cuenca", [[-32.1, -70.15], [-30.85, -67.55]]], ["Río Castaño", [[-31.28, -69.68], [-30.86, -69.37]], "cas2"], ["Camino a Casposo", [[-31.36, -69.66], [-31.19, -69.39]], "cas2"], ["Calingasta y La Junta", [[-31.42, -69.5], [-31.24, -69.33]], "pat3"],
  ["Barreal", [[-31.72, -69.56], [-31.55, -69.4]], "pat1"], ["Camino a Los Azules", [[-31.42, -70.1], [-31.05, -69.4]], "cal"], ["Río Blanco · camino a El Pachón", [[-32.05, -70.35], [-31.55, -69.65]], "bla"], ["Caracoles y Punta Negra", [[-31.56, -69.08], [-31.34, -68.78]], "car"],
  ["Embalse de Ullum", [[-31.54, -68.83], [-31.42, -68.62]], "ull"], ["Ullum – Albardón", [[-31.53, -68.67], [-31.41, -68.48]], "val1"], ["Calle Rodríguez y Alto de Sierra", [[-31.55, -68.53], [-31.43, -68.33]], "val2"], ["Caucete", [[-31.72, -68.42], [-31.52, -68.2]], "val3"],
  ["25 de Mayo", [[-31.98, -68.4], [-31.68, -68.1]], "val4"], ["Encón", [[-32.35, -68.35], [-31.9, -67.6]], "val5"]];

/* ---------------------------------------------------------------- mapa */
const mapa = L.map("mapa", { zoomControl: true, minZoom: 8, maxZoom: 18, zoomSnap: .5, fadeAnimation: false });
const esri = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, attribution: "Fondo: Esri, Maxar, Earthstar Geographics" }).addTo(mapa);
const osm = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap" });
const nombres = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, pane: "overlayPane", opacity: .85 });
mapa.attributionControl.addAttribution("Agua observada © DAMS S.R.L. · caminos © OpenStreetMap, IGN"); L.control.scale({ imperial: false }).addTo(mapa);
[["img", 250], ["mod", 300], ["izq", 310], ["der", 312], ["agua", 340], ["lineas", 400], ["puntos", 450]].forEach(([p, z]) => { mapa.createPane(p); mapa.getPane(p).style.zIndex = z; });
["izq", "der", "agua", "img", "mod"].forEach(p => mapa.getPane(p).style.pointerEvents = "none");
const R_LIN = L.svg({ pane: "lineas" }), R_PTO = L.svg({ pane: "puntos" });
const G = {}; ["img", "agua", "caminos", "lugares", "rios", "modelo"].forEach(k => G[k] = L.layerGroup()); ["img", "agua", "caminos", "lugares"].forEach(k => G[k].addTo(mapa));
[["prof_200"], ["cal_prof_200"], ["sj_prof_100"]].forEach(([c]) => L.tileLayer(`teselas/${c}/{z}/{x}/{y}.png?v=${VER}`, { pane: "mod", minNativeZoom: 9, maxNativeZoom: 15, maxZoom: 18, opacity: .8, errorTileUrl: "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==" }).addTo(G.modelo));
L.control.layers({ "Fondo fijo (Esri)": esri, "Mapa (OpenStreetMap)": osm }, { "Imagen satelital elegida": G.img, "Agua observada": G.agua, "Caminos y rutas": G.caminos, "Puntos de referencia": G.lugares, "Eje de los ríos": G.rios, "Nombres de lugares": nombres, "Modelación (sólo referencia)": G.modelo }, { position: "topright" }).addTo(mapa);
mapa.on("overlayadd overlayremove", () => leyenda());

/* ---------------------------------------------------------------- pasadas de los satélites */
const PC = "https://planetarycomputer.microsoft.com/api", BB = [-70.3, -32.4, -67.45, -30.75];
const iso = d => d.toISOString().slice(0, 10);
async function buscar(fuente, hasta) {
  const h = hasta ? new Date(hasta + "T23:59:59Z") : new Date(Date.now() + 864e5), d = new Date(h - (fuente === "s2" ? 50 : 40) * 864e5), dt = `${iso(d)}T00:00:00Z/${iso(h)}T23:59:59Z`;
  if (fuente === "s2") {
    const r = await fetch("https://earth-search.aws.element84.com/v1/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ collections: ["sentinel-2-l2a"], bbox: BB, datetime: dt, limit: 400,
      fields: { include: ["id", "geometry", "properties.eo:cloud_cover", "properties.datetime", "properties.grid:code", "properties.s2:nodata_pixel_percentage"], exclude: ["assets", "links", "bbox"] } }) });
    if (!r.ok) throw new Error("Earth Search " + r.status); return agrupar((await r.json()).features.map(f => ({ id: f.id, t: f.properties.datetime, g: f.properties["grid:code"].slice(5), n: Math.round(f.properties["eo:cloud_cover"]), v: Math.round(f.properties["s2:nodata_pixel_percentage"] || 0), p: (f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates).map(q => q[0]) })));
  }
  const r = await fetch(PC + "/stac/v1/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ collections: ["sentinel-1-rtc"], bbox: [-70, -32.3, -67.6, -30.9], datetime: dt, limit: 100 }) });
  if (!r.ok) throw new Error("Planetary Computer " + r.status); const P = {};
  (await r.json()).features.forEach(f => { const t = f.properties.datetime, k = local(t) + f.properties["sat:relative_orbit"]; (P[k] = P[k] || { k: "r" + k, f: local(t), t, orb: f.properties["sat:relative_orbit"], escenas: [] }).escenas.push({ id: f.id, bb: f.bbox }); });
  return Object.values(P).sort((a, b) => b.t < a.t ? -1 : 1);
}
const local = t => iso(new Date(new Date(t) - 3 * 36e5)).replace(/-/g, "");
function agrupar(l) {
  const P = {}; l.forEach(e => { if (!cajaMGRS(e.g) || e.t.slice(14, 16) < "40") return; // la órbita de las 14:31 UTC sólo roza el este de Encón
     const k = e.t.slice(0, 10).replace(/-/g, "") + (e.t.slice(14, 16) >= "45" ? "o" : "e"), p = P[k] = P[k] || { k, f: local(e.t), t: e.t, oeste: k.endsWith("o"), m: {} }; if (!p.m[e.g] || p.m[e.g].id < e.id) p.m[e.g] = e; });
  return Object.values(P).map(p => { p.escenas = Object.values(p.m).sort((a, b) => a.v - b.v); delete p.m; return p; }).sort((a, b) => b.t < a.t ? -1 : 1);
}
/* nubosidad y cobertura de la pasada en lo que se está mirando */
function enVista(p) {
  const b = mapa.getBounds(), [x0, y0] = utm(b.getSouth(), b.getWest()), [x1, y1] = utm(b.getNorth(), b.getEast()), [cx, cy] = [(x0 + x1) / 2, (y0 + y1) / 2]; let s = 0, n = 0, cen = null, dm = 1e12;
  for (const e of p.escenas) { const q = cajaMGRS(e.g), w = Math.max(0, Math.min(x1, q[2]) - Math.max(x0, q[0])), h = Math.max(0, Math.min(y1, q[3]) - Math.max(y0, q[1])), a = w * h * (1 - e.v / 100); if (a <= 0) continue; s += a; n += a * e.n; const d = Math.hypot((q[0] + q[2]) / 2 - cx, (q[1] + q[3]) / 2 - cy); if (d < dm) { dm = d; cen = e; } }
  const c = mapa.getCenter(), pt = [c.lng, c.lat], ve = p.escenas.some(e => !e.p || e.p.some(q => dentro(pt, q)));
  return { nubes: s ? Math.round(n / s) : null, cen, ve: ve && s > 0 };
}
function pintarPasadas() {
  const c = $("#pasadas"), l = E.pasadas[E.fuente]; $("#modo").hidden = E.fuente === "s1";
  if (!l.length) { c.innerHTML = '<p class="nota">No hay imágenes en estas fechas.</p>'; return; }
  c.innerHTML = l.map((p, i) => {
    const d = new Date(p.f.slice(0, 4), +p.f.slice(4, 6) - 1, +p.f.slice(6)), v = E.fuente === "s2" ? enVista(p) : { ve: p.escenas.some(e => { const q = mapa.getCenter(); return q.lng > e.bb[0] + .25 && q.lng < e.bb[2] - .25 && q.lat > e.bb[1] && q.lat < e.bb[3]; }) };
    const nub = v.nubes == null ? "" : `<i class="nub" title="${v.nubes} % de nubes en lo que se ve"><b style="width:${v.nubes}%"></b></i><span>${v.nubes} % nubes</span>`, ag = E.fuente === "s2" ? E.I && E.I.fechas[p.f] : RAD[p.f];
    return `<button class="pas${E.img && E.img.k === p.k ? " activa" : ""}${v.ve ? "" : " fuera"}" data-i="${i}">${v.cen ? `<img loading="lazy" alt="" src="${rutaS2(v.cen.id)}preview.jpg">` : `<em class="rad">))</em>`}<div><strong>${DIA[d.getDay()]} ${d.getDate()} ${MES[d.getMonth()]}${d.getFullYear() === new Date().getFullYear() ? "" : " " + d.getFullYear()}</strong>
      <small>${v.ve ? (E.fuente === "s2" ? nub : "órbita " + p.orb + " · " + new Date(new Date(p.t) - 3 * 36e5).toISOString().slice(11, 16) + " h") : "no cubre esta zona"}</small></div>${ag ? '<span class="gota" title="Con agua detectada">💧</span>' : ""}</button>`;
  }).join("");
}
async function cargarPasadas(hasta) {
  const f = E.fuente; $("#pasadas").innerHTML = '<p class="nota">Buscando las últimas imágenes…</p>';
  try { E.pasadas[f] = await buscar(f, hasta); } catch (e) { console.warn(e); if (f === "s2") E.pasadas.s2 = agrupar((await traer("datos/pasadas.json").catch(() => ({ l: [] }))).l); else { $("#pasadas").innerHTML = '<p class="nota">El servicio de radar no responde. Probá de nuevo en un rato.</p>'; return; } }
  if (f === E.fuente) pintarPasadas();
}
$("#pasadas").addEventListener("click", e => { const b = e.target.closest(".pas"); if (!b) return; const p = E.pasadas[E.fuente][b.dataset.i]; if (E.comp) salirComparar(); E.img = E.img && E.img.k === p.k ? null : p; if (!mapa.hasLayer(G.img)) G.img.addTo(mapa);
  if (E.img && E.fuente === "s2" && E.I.fechas[p.f]) E.agua = p.f; else if (!E.img) E.agua = "reciente"; $("#agua-fecha").value = E.agua; dibujar(); pintarPasadas(); });
$("#pasadas").addEventListener("error", e => { if (e.target.tagName === "IMG") e.target.style.visibility = "hidden"; }, true);

/* ---------------------------------------------------------------- dibujo */
let _car = 0;
function espera(l) { l.on("loading", () => { _car++; est(); }).on("load", () => { _car = Math.max(0, _car - 1); est(); }).on("remove", () => { _car = 0; est(); }).on("tileerror", () => { }); return l; }
function est(t) { const e = $("#estado"); e.hidden = !(_car > 0 || t); e.textContent = t || "Cargando la imagen satelital…"; }
function capaImg(p, pane) {
  if (p.k[0] !== "r") return espera(new L.CapaS2(p, E.modo, { pane }));
  const g = L.layerGroup(); p.escenas.forEach(e => espera(L.tileLayer(`${PC}/data/v1/item/tiles/WebMercatorQuad/{z}/{x}/{y}@1x?collection=sentinel-1-rtc&item=${e.id}&assets=vv&rescale=0,0.4&resampling=bilinear&color_formula=Gamma%20R%201.5&format=png`, { pane, maxNativeZoom: 14, maxZoom: 18, bounds: [[e.bb[1], e.bb[0]], [e.bb[3], e.bb[2]]], attribution: "Sentinel-1: Copernicus (ESA) · Microsoft Planetary Computer" })).addTo(g)); return g;
}
const datoAgua = f => traer(`datos/agua/${f}.json`);
let turno = 0, D = {}, RAD = {}; const esRadar = () => !E.comp && E.img && E.img.k[0] === "r";
async function dibujar() {
  const n = ++turno; let a = null, b = null;
  try { if (E.comp) [a, b] = await Promise.all([datoAgua(E.a), datoAgua(E.b)]); else if (E.agua !== "no" && !esRadar()) a = await datoAgua(E.agua); } catch (e) { console.warn(e); est("No se pudo cargar el agua observada"); }
  if (n !== turno) return; G.img.clearLayers(); G.agua.clearLayers(); D = { a, b }; _car = 0; est();
  const cort = E.comp && E.cmodo === "cortina"; $("#cortina").hidden = !cort; ["izq", "der"].forEach(p => mapa.getPane(p).style.clip = "");
  if (E.comp) {
    const pa = pasadaDe(E.a), pb = pasadaDe(E.b);
    if (cort) {
      if (pa) pa.forEach(p => capaImg(p, "izq").addTo(G.img)); if (pb) pb.forEach(p => capaImg(p, "der").addTo(G.img));
      if (a) new L.CapaAgua(a, null, { pane: "izq", zIndex: 5 }).addTo(G.agua); if (b) new L.CapaAgua(b, null, { pane: "der", zIndex: 5 }).addTo(G.agua);
      $("#cortina-izq").textContent = "◀ " + fLarga(E.a); $("#cortina-der").textContent = fLarga(E.b) + " ▶"; recortar();
    } else { if (pb) pb.forEach(p => capaImg(p, "img").addTo(G.img)); if (a && b) new L.CapaAgua(a, b, { pane: "agua" }).addTo(G.agua); }
  } else {
    if (E.img) capaImg(E.img, "img").addTo(G.img);
    if (a) new L.CapaAgua(a, null, { pane: "agua" }).addTo(G.agua);
    if (esRadar() && RAD[E.img.f]) L.geoJSON(RAD[E.img.f], { pane: "lineas", renderer: R_LIN, style: { color: "#00e5ff", weight: 7, opacity: .85, lineCap: "butt" }, onEachFeature: (f, y) => y.bindTooltip(`Señal de agua · km ${f.properties.km} a ${f.properties.km + 1}`, { sticky: true, className: "rotulo-mapa" }) }).addTo(G.agua);
  }
  leyenda(); notaAgua(); tablaComp(); grafico();
}
/* imágenes de una fecha con agua detectada (puede haber dos pasadas el mismo día) */
const pasadaDe = f => { const l = (E.arch || []).filter(p => p.f === f); return l.length ? l : null; };
const cortina = $("#cortina"), rango = $("#cortina-rango");
function recortar() { if (cortina.hidden) return; const t = mapa.getSize(), x = t.x * rango.value / 100, nw = mapa.containerPointToLayerPoint([0, 0]), se = mapa.containerPointToLayerPoint(t), cx = nw.x + x;
  mapa.getPane("izq").style.clip = `rect(${nw.y}px, ${cx}px, ${se.y}px, ${nw.x}px)`; mapa.getPane("der").style.clip = `rect(${nw.y}px, ${se.x}px, ${se.y}px, ${cx}px)`; $(".cortina-linea").style.left = x + "px"; }
rango.addEventListener("input", recortar); mapa.on("move zoom resize viewreset", recortar);

function leyenda() {
  const b = [], sw = (c, t, x = "") => `<div class="it"><span class="sw ${x}" style="background:${c}"></span>${t}</div>`, rgb = c => `rgb(${c})`;
  if (esRadar()) { if (RAD[E.img.f] && mapa.hasLayer(G.agua)) b.push("<h4>Agua según el radar</h4>" + sw("#00e5ff", "Kilómetro con señal de agua, de Ullum a Caucete")+ "<span>Un hueco no asegura que esté seco.</span>"); }
  else if (mapa.hasLayer(G.agua) && (E.comp || E.agua !== "no")) {
    if (E.comp && E.cmodo === "cambio") b.push(`<h4>Del ${fCorta(E.a)} al ${fCorta(E.b)}</h4>` + sw(rgb(AGUA.nuevo), "Agua nueva") + sw(rgb(AGUA.mismo), "Con agua las dos veces") + sw(rgb(AGUA.menos), "Se retiró el agua") + `<div class="it"><span class="sw nov"></span>No se ve en alguna de las dos</div>`);
    else b.push(`<h4>Agua observada</h4>` + sw("rgba(0,200,255,.7)", E.comp ? "Agua en cada fecha" : E.agua === "reciente" ? "Última imagen sin nubes de cada lugar" : "Agua el " + fLarga(E.agua)) + `<div class="it"><span class="sw punt"></span>Hilo de agua más angosto que el píxel</div>` + (E.agua === "reciente" && !E.comp ? "" : `<div class="it"><span class="sw nov"></span>No se ve (nubes, nieve o sombra)</div>`));
  }
  if (mapa.hasLayer(G.img) && (E.img || E.comp)) { const r = E.img && E.img.k[0] === "r"; b.push(`<h4>Imagen${E.comp ? "" : " · " + fLarga(E.img.f)}</h4>` + (r ? sw("#111", "Oscuro: superficie lisa, como el agua quieta") + sw("#ddd", "Claro: superficie rugosa") : E.modo === "ir" ? sw("#0b2350", "Agua: azul oscuro") + sw("#4fd23a", "Vegetación") + sw("#c99a9a", "Suelo seco") : E.modo === "agua" ? sw("#00c8ff", "Con índice de agua, sin depurar") : "<span>Color natural, píxel de 10 m</span>")); }
  if (mapa.hasLayer(G.caminos)) b.push("<h4>Caminos</h4>" + sw("#ff5fd2", "Acceso a Casposo", "linea") + sw("#ffd84a", "A Los Azules", "linea") + sw("#ff9d5c", "A El Pachón", "linea") + sw("#fff", "Rutas", "linea"));
  if (mapa.hasLayer(G.modelo)) b.push("<h4>Modelación de referencia</h4><span>Profundidad con 200 m³/s en Calingasta y 100 m³/s aguas abajo de Ullum. No es agua observada.</span>");
  $("#leyenda").innerHTML = b.map(x => `<div class="bloque">${x}</div>`).join("");
}
$("#leyenda").addEventListener("click", () => $("#leyenda").classList.toggle("mini"));

/* ---------------------------------------------------------------- agua, comparación y gráfico */
const nomT = k => (E.I.tramos.find(t => t[0] === k) || [])[1];
/* aclaraciones por fecha (indice.json): lo que la imagen sola no explica */
const aclara = f => { const q = (E.I.notas || {})[f]; return q && q[0].includes(E.tramo) ? " " + q[1] : ""; };
function notaAgua() {
  const n = $("#agua-nota"); if (E.comp) { n.textContent = "Se muestran las dos fechas elegidas abajo." + (aclara(E.b) || aclara(E.a)); return; } if (esRadar()) { n.textContent = RAD[E.img.f] ? `Radar del ${fLarga(E.img.f)}: señal de agua hasta el km ${Math.max(...RAD[E.img.f].features.map(f => f.properties.km))} desde Ullum.` : "Esta imagen de radar no tiene el agua detectada."; return; } if (E.agua === "no") { n.textContent = ""; return; }
  const sin = E.img && !E.I.fechas[E.img.f] ? `La imagen del ${fCorta(E.img.f)} no tiene el agua detectada: el celeste es de otra fecha. ` : ""; if (E.agua === "reciente") { const u = D.a && D.a.usa[E.tramo], l = u && Object.entries(u).sort((a, b) => b[1] - a[1]); n.textContent = sin + (l && l.length ? `${nomT(E.tramo)}: ${l.slice(0, 3).map(([f, p]) => `${fCorta(f)} (${Math.round(p * 100)} %)`).join(", ")}.${aclara(l[0][0])}` : ""); return; }
  const s = E.I.fechas[E.agua][E.tramo]; n.textContent = !s || s[1] < .05 ? `${nomT(E.tramo)}: no se ve en esta fecha.` : `${nomT(E.tramo)}: ${fmt(s[0], 2)} km² de agua` + (s[1] < .9 ? `, con el ${Math.round(s[1] * 100)} % del cauce a la vista.` : ".") + aclara(E.agua);
}
function tramosEnVista() { const b = mapa.getBounds(); return E.I.tramos.filter(t => { const q = t[2]; return q && !(q[0] > b.getEast() || q[2] < b.getWest() || q[1] > b.getNorth() || q[3] < b.getSouth()); }).map(t => t[0]); }
/* el tramo del gráfico acompaña a lo que se está mirando */
function seguirVista() {
  if (!E.I || mapa.getZoom() < 10) return; const v = tramosEnVista(), c = mapa.getCenter(); if (!v.length) return;
  const d = k => { const q = E.I.tramos.find(t => t[0] === k)[2]; return Math.hypot(Math.max(q[0] - c.lng, 0, c.lng - q[2]), Math.max(q[1] - c.lat, 0, c.lat - q[3])) + .1 * Math.hypot((q[0] + q[2]) / 2 - c.lng, (q[1] + q[3]) / 2 - c.lat); };
  const k = v.sort((a, b) => d(a) - d(b))[0]; if (k === E.tramo || (v.includes(E.tramo) && d(E.tramo) < d(k) + .02)) return;
  E.tramo = k; $("#tramo").value = k; if (E.comp) { if (E.auto) { [E.a, E.b] = mejorPar(); dibujar(); } opcionesComp(); } notaAgua(); grafico();
}
function tablaComp() {
  const c = $("#comp-tabla"); if (!E.comp) { c.innerHTML = ""; return; } const A = E.I.fechas[E.a], B = E.I.fechas[E.b], v = s => s && s[1] >= .85;
  c.innerHTML = `<table><tr><th>Agua (km²)</th><th class="n">${fCorta(E.a)}</th><th class="n">${fCorta(E.b)}</th><th class="n">Cambio</th></tr>` + tramosEnVista().map(k => { const a = A[k], b = B[k], d = v(a) && v(b) ? b[0] - a[0] : null, m = s => v(s) ? fmt(s[0], 2) : s && s[1] >= .05 ? '<span title="Con nubes">nubes</span>' : "–"; return `<tr><td>${nomT(k)}</td><td class="n">${m(a)}</td><td class="n">${m(b)}</td><td class="n"><b>${d == null ? "–" : (d > 0 ? "+" : "") + fmt(d, 2)}</b></td></tr>`; }).join("") + "</table>";
}
function mejorPar() {   // última fecha con el tramo a la vista y la primera de la temporada
  const l = Object.keys(E.I.fechas).filter(f => (E.I.fechas[f][E.tramo] || [0, 0])[1] >= .93), t = l.filter(f => f >= "20261001"); return t.length > 1 ? [t[0], t[t.length - 1]] : l.length > 1 ? [l[0], l[l.length - 1]] : ["20261105", "20261215"];
}
function opcionesComp() { const l = Object.keys(E.I.fechas).reverse(); ["a", "b"].forEach(k => { $("#comp-" + k).innerHTML = l.map(f => { const s = E.I.fechas[f][E.tramo]; return `<option value="${f}">${fLarga(f)}${!s || s[1] < .05 ? " · no se ve" : s[1] < .85 ? " · con nubes" : ""}</option>`; }).join(""); $("#comp-" + k).value = E[k]; }); }
function comparar() { seguirVista(); E.comp = E.auto = true; [E.a, E.b] = mejorPar(); opcionesComp(); $("#comp").hidden = false; const b = $("#comp-btn"); b.textContent = "Salir"; b.classList.add("activa"); b.setAttribute("aria-pressed", "true"); dibujar(); pintarPasadas(); }
function salirComparar() { E.comp = false; $("#comp").hidden = true; const b = $("#comp-btn"); b.textContent = "Comparar"; b.classList.remove("activa"); b.setAttribute("aria-pressed", "false"); }
$("#comp-btn").addEventListener("click", () => { if (E.comp) { salirComparar(); dibujar(); } else comparar(); });
["a", "b"].forEach(k => $("#comp-" + k).addEventListener("change", e => { E[k] = e.target.value; E.auto = false; dibujar(); }));
function grafico() {
  const fs = Object.keys(E.I.fechas), v = fs.map(f => [f, ...(E.I.fechas[f][E.tramo] || [0, 0])]).filter(d => d[2] >= .05), W = 388, H = 168, x0 = 30, y0 = 12, hb = 104, mx = Math.max(...v.filter(d => d[2] >= .85).map(d => d[1]), .01);
  if (!v.length) { $("#grafico").innerHTML = '<p class="nota">Todavía no hay imágenes de este tramo.</p>'; return; }
  const p = 10 ** Math.floor(Math.log10(mx)), pas = [.2, .5, 1, 2, 5].map(k => k * p).find(k => mx / k <= 5), dec = Math.max(0, -Math.floor(Math.log10(pas) + 1e-9)), tope = Math.ceil(mx / pas - 1e-9) * pas, w = (W - x0 - 4) / v.length, y = q => y0 + hb - q / tope * hb; let s = "";
  for (let k = 0; k <= tope / pas + .01; k++) s += `<line x1="${x0}" x2="${W}" y1="${y(k * pas)}" y2="${y(k * pas)}" class="gr"/><text x="${x0 - 5}" y="${y(k * pas) + 3}" text-anchor="end">${fmt(k * pas, dec)}</text>`;
  v.forEach(([f, k, vis], i) => { const x = x0 + i * w, bw = Math.min(w - 2, 22), xb = x + (w - bw) / 2, ok = vis >= .85, act = E.comp ? f === E.a || f === E.b : f === E.agua, h = Math.max(k / tope * hb, 1.5);
    s += ok ? `<path d="M${xb},${y0 + hb}v${-Math.max(h - 3, 0)}q0,${-Math.min(3, h)} 3,${-Math.min(3, h)}h${bw - 6}q3,0 3,${Math.min(3, h)}v${Math.max(h - 3, 0)}z" class="ba${act ? " act" : ""}"/>` : `<rect x="${xb}" y="${y0 + hb - 5}" width="${bw}" height="5" class="nb"/>`;
    s += `<text transform="translate(${x + w / 2 + 3},${y0 + hb + 7}) rotate(-90)" text-anchor="end"${act ? ' class="act"' : ""}>${fCorta(f)}</text><rect x="${x}" y="0" width="${w}" height="${H}" fill="transparent" data-f="${f}" data-t="${fLarga(f)}: ${ok ? fmt(k, 2) + " km² de agua" : "con nubes, se ve el " + Math.round(vis * 100) + " % del cauce"}"/>`; });
  $("#grafico").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Superficie de agua por fecha en ${nomT(E.tramo)}">${s}</svg><p class="nota" id="g-dato">km² de agua por imagen. Gris: con nubes. Tocá una barra para verla en el mapa.</p>`;
}
$("#grafico").addEventListener("mousemove", e => { if (e.target.dataset.t) $("#g-dato").textContent = e.target.dataset.t; });
$("#grafico").addEventListener("click", e => { const f = e.target.dataset.f; if (!f) return; if (E.comp) { E.b = f; E.auto = false; $("#comp-b").value = f; } else { E.agua = f; $("#agua-fecha").value = f; const p = pasadaDe(f); if (p) { E.img = p.find(q => enVista(q).ve) || p[0]; if (E.fuente === "s2") pintarPasadas(); } } dibujar(); });
$("#agua-fecha").addEventListener("change", e => { E.agua = e.target.value; if (E.comp) salirComparar(); dibujar(); });
$("#tramo").addEventListener("change", e => { E.tramo = e.target.value; const q = E.I.tramos.find(t => t[0] === E.tramo)[2]; if (E.comp) { if (E.auto) { [E.a, E.b] = mejorPar(); dibujar(); } opcionesComp(); } if (q) mapa.fitBounds([[q[1], q[0]], [q[3], q[2]]]); notaAgua(); grafico(); });
function seg(id, fn) { $(id).addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; $$("button", $(id)).forEach(x => x.classList.toggle("activa", x === b)); fn(b.dataset.v); }); }
seg("#fuente", v => { E.fuente = v; E.pasadas[v].length ? pintarPasadas() : cargarPasadas($("#hasta").value); });
seg("#modo", v => { E.modo = v; dibujar(); }); seg("#comp-modo", v => { E.cmodo = v; dibujar(); });
$("#hasta").addEventListener("change", e => cargarPasadas(e.target.value)); $("#hoy").addEventListener("click", () => { $("#hasta").value = ""; cargarPasadas(); });
$("#boton-panel").addEventListener("click", () => { $("#panel").classList.toggle("oculto"); setTimeout(() => mapa.invalidateSize(), 60); });
let _mv; mapa.on("moveend", () => { clearTimeout(_mv); _mv = setTimeout(() => { if (E.fuente === "s2" || E.pasadas.s1.length) pintarPasadas(); seguirVista(); if (E.comp) tablaComp(); }, 250); });

/* tocar el agua: de qué fecha es */
const dentro = (p, r) => { let d = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) if (r[i][1] > p[1] !== r[j][1] > p[1] && p[0] < (r[j][0] - r[i][0]) * (p[1] - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) d = !d; return d; };
const toca = (d, p) => d && d.agua.features.find(f => { const g = f.geometry; return (g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : []).some(q => dentro(p, q[0]) && !q.slice(1).some(h => dentro(p, h))); });
mapa.on("click", e => { if (!mapa.hasLayer(G.agua)) return; const p = [e.latlng.lng, e.latlng.lat], a = toca(D.a, p), b = toca(D.b, p); if (!a && !b) return;
  L.popup().setLatLng(e.latlng).setContent(E.comp ? `<b>${a && b ? "Con agua las dos veces" : b ? "Agua nueva" : "Se retiró el agua"}</b><br>${fLarga(E.a)}: ${a ? "con agua" : "sin agua"}<br>${fLarga(E.b)}: ${b ? "con agua" : "sin agua"}` : `<b>Agua observada</b><br>${fLarga(a.properties.f || E.agua)} · Sentinel-2`).openOn(mapa); });

/* ---------------------------------------------------------------- caminos, ríos y lugares */
const COL = { casposo: "#ff5fd2", azules: "#ffd84a", pachon: "#ff9d5c", ruta: "#ffffff" };
async function referencias() {
  const [c, k, r, l] = await Promise.all(["caminos", "caminos_km", "rios", "lugares"].map(n => traer(`datos/${n}.geojson`)));
  c.features.sort((a, b) => (a.properties.tipo !== "ruta") - (b.properties.tipo !== "ruta"));
  L.geoJSON(c, { pane: "lineas", renderer: R_LIN, interactive: false, style: { color: "#10203a", weight: 5, opacity: .55 }, filter: f => f.properties.tipo !== "ruta" }).addTo(G.caminos);
  L.geoJSON(c, { pane: "lineas", renderer: R_LIN, style: f => ({ color: COL[f.properties.tipo], weight: f.properties.tipo === "ruta" ? 1.6 : 2.8, opacity: f.properties.tipo === "ruta" ? .75 : 1 }), onEachFeature: (f, y) => y.bindTooltip(f.properties.nombre + (f.properties.km ? ` · ${fmt(f.properties.km, 0)} km desde Calingasta` : ""), { sticky: true, className: "rotulo-mapa" }) }).addTo(G.caminos);
  L.geoJSON(r, { pane: "lineas", renderer: R_LIN, style: { color: "#6fd3ff", weight: 1.5, opacity: .9, dashArray: "6 5" }, onEachFeature: (f, y) => y.bindTooltip(f.properties.rio, { sticky: true, className: "rotulo-mapa" }) }).addTo(G.rios);
  const T = { l: ["#f3c323", 4.5], p: ["#ffffff", 4], d: ["#ff7b5a", 5.5], m: ["#ff5fd2", 5.5], n: ["#6fd3ff", 5] }, rot = [];
  L.geoJSON(l, { pointToLayer: (f, ll) => { const [co, ra] = T[f.properties.t]; const m = L.circleMarker(ll, { pane: "puntos", renderer: R_PTO, radius: ra, color: "#10203a", weight: 1.5, fillColor: co, fillOpacity: 1 }).bindTooltip(f.properties.n, { permanent: true, direction: "right", offset: [6, 0], className: "rotulo-mapa hito" }); rot.push([m, f.properties.z]); return m; } }).addTo(G.lugares);
  L.geoJSON(k, { pointToLayer: (f, ll) => { const m = L.circleMarker(ll, { pane: "puntos", renderer: R_PTO, radius: 2.5, color: "#10203a", weight: 1, fillColor: COL[f.properties.tipo], fillOpacity: 1, interactive: false }).bindTooltip(f.properties.t, { permanent: true, direction: "right", offset: [4, 0], className: "km-mapa" }); rot.push([m, 11.5]); return m; } }).addTo(G.caminos);
  const ver = () => { const z = mapa.getZoom(); rot.forEach(([m, q]) => z >= q ? m.openTooltip() : m.closeTooltip()); }; mapa.on("zoomend", ver); G.lugares.on("add", ver); G.caminos.on("add", ver); mapa.on("overlayadd", ver); ver();
}
$("#metodo").innerHTML = `<p>Las imágenes se leen en el momento desde los archivos públicos de los satélites: cuando se publica una nueva, aparece sola en la lista. Sentinel-2 pasa por la cuenca con dos franjas: una ve la cordillera hasta Pachaco y la otra, de Calingasta a Encón.</p>
<p>El agua se detecta con las bandas verde e infrarroja de onda corta (índice MNDWI), porque en color natural el agua del deshielo es marrón como la grava. El umbral se ajusta en cada imagen. Se descartan nubes, nieve, sombras y lo que está a más de 5 o 6 m sobre el río. El píxel es de 10 m: los brazos más angostos pueden no verse. Por eso, con el río muy bajo (otoño e invierno) no se publica el agua detectada, sólo la imagen. La fecha con 💧 ya tiene el agua detectada; en las demás, «Resaltar agua» muestra el índice sin depurar.</p>
<p>Radar: el agua quieta se ve oscura; la de un río rápido y con piedras, no siempre.</p>
<p class="nota">Contiene datos modificados de Copernicus Sentinel (ESA), vía Earth Search (Element 84, AWS) y Microsoft Planetary Computer. Caminos, embalses y diques: © colaboradores de OpenStreetMap (ODbL); rutas del valle: Instituto Geográfico Nacional. Terreno: Copernicus GLO-30. Fondo: Esri World Imagery. Detección y visor: © 2026 DAMS S.R.L. Información orientativa: no reemplaza los avisos oficiales.</p>`;

/* ---------------------------------------------------------------- arranque */
(async () => {
  $("#ir-a").innerHTML = ZONAS.map((z, i) => `<option value="${i}">${z[0]}</option>`).join("");
  $("#ir-a").addEventListener("change", e => { const z = ZONAS[e.target.value]; mapa.fitBounds(z[1]); if (z[2] && E.I) { E.tramo = z[2]; $("#tramo").value = z[2]; if (E.comp) { E.auto = true; [E.a, E.b] = mejorPar(); opcionesComp(); dibujar(); } else { notaAgua(); grafico(); } } });
  const h = location.hash.match(/^#(\d+(?:\.\d+)?)\/(-?[\d.]+)\/(-?[\d.]+)/); h ? mapa.setView([+h[2], +h[3]], +h[1]) : mapa.fitBounds(ZONAS[0][1]);
  mapa.on("moveend", () => { const c = mapa.getCenter(); history.replaceState(null, "", `#${mapa.getZoom()}/${c.lat.toFixed(4)}/${c.lng.toFixed(4)}`); });
  if (innerWidth < 860) $("#leyenda").classList.add("mini");
  const [I, P, Ra] = await Promise.all([traer("datos/agua/indice.json"), traer("datos/pasadas.json").catch(() => ({ l: [] })), traer("datos/agua/radar.json").catch(() => ({}))]); E.I = I; RAD = Ra; E.arch = agrupar(P.l);
  $("#agua-fecha").innerHTML = `<option value="reciente">Lo más reciente en cada lugar</option>` + Object.keys(I.fechas).reverse().map(f => `<option value="${f}">${fLarga(f)}</option>`).join("") + `<option value="no">No mostrar</option>`;
  $("#tramo").innerHTML = I.tramos.map(t => `<option value="${t[0]}">${t[1]}</option>`).join(""); $("#tramo").value = E.tramo;
  referencias(); dibujar(); cargarPasadas();
})();
