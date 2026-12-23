/* Capas propias del visor: imágenes Sentinel-2 leídas en el navegador desde el archivo público de AWS, y agua observada. */
"use strict";
/* ---- UTM 19S (WGS84), serie de Krüger */
const utm = (() => {
  const a = 6378137, f = 1 / 298.257223563, n = f / (2 - f), A = a / (1 + n) * (1 + n * n / 4 + n ** 4 / 64), k0 = .9996, l0 = -69 * Math.PI / 180, e = Math.sqrt(f * (2 - f));
  const al = [n / 2 - 2 / 3 * n * n + 5 / 16 * n ** 3, 13 / 48 * n * n - 3 / 5 * n ** 3, 61 / 240 * n ** 3];
  return (lat, lon) => {
    const p = lat * Math.PI / 180, l = lon * Math.PI / 180 - l0, s = Math.sin(p), t = Math.sinh(Math.atanh(s) - e * Math.atanh(e * s)), xi = Math.atan2(t, Math.cos(l)), et = Math.atanh(Math.sin(l) / Math.sqrt(1 + t * t));
    let x = et, y = xi; al.forEach((c, j) => { const m = 2 * (j + 1); x += c * Math.cos(m * xi) * Math.sinh(m * et); y += c * Math.sin(m * xi) * Math.cosh(m * et); });
    return [500000 + k0 * A * x, 1e7 + k0 * A * y];
  };
})();
/* ---- lectura de los GeoTIFF en la nube */
const COG = {
  pool: null, abiertos: new Map(),
  abrir(u) {
    if (!this.pool) this.pool = new GeoTIFF.Pool(Math.min(navigator.hardwareConcurrency || 4, 6));
    let t = this.abiertos.get(u);
    if (!t) {
      t = GeoTIFF.fromUrl(u, { cache: true, blockSize: 65536, cacheSize: 200 }).then(async g => {
        const n = await g.getImageCount(), im = await Promise.all(Array.from({ length: n }, (_, i) => g.getImage(i))), o = im[0].getOrigin(), r = im[0].getResolution()[0], w = im[0].getWidth();
        return { x0: o[0], y1: o[1], im: im.map(i => ({ i, res: r * w / i.getWidth(), w: i.getWidth(), h: i.getHeight() })) };
      });
      t.catch(() => this.abiertos.delete(u)); this.abiertos.set(u, t);
      if (this.abiertos.size > 36) this.abiertos.delete(this.abiertos.keys().next().value);
    } else { this.abiertos.delete(u); this.abiertos.set(u, t); }
    return t;
  },
  /* lee la parte del archivo que cae en la tesela, en la resolución justa; devuelve un muestreador (E, N) -> índice */
  async leer(u, caja, res, signal) {
    const g = await this.abrir(u); let k = 0; while (k + 1 < g.im.length && g.im[k + 1].res <= res * 1.25) k++;
    const m = g.im[k], c0 = Math.max(Math.floor((caja[0] - g.x0) / m.res) - 1, 0), c1 = Math.min(Math.ceil((caja[2] - g.x0) / m.res) + 1, m.w), f0 = Math.max(Math.floor((g.y1 - caja[3]) / m.res) - 1, 0), f1 = Math.min(Math.ceil((g.y1 - caja[1]) / m.res) + 1, m.h);
    if (c1 <= c0 || f1 <= f0) return null;
    const d = await m.i.readRasters({ window: [c0, f0, c1, f1], pool: this.pool, signal }), w = c1 - c0, h = f1 - f0;
    return { d, en: (x, y) => { const c = Math.floor((x - g.x0) / m.res) - c0, f = Math.floor((g.y1 - y) / m.res) - f0; return c < 0 || f < 0 || c >= w || f >= h ? -1 : f * w + c; } };
  }
};
const MGRS_X = { C: 300000, D: 399960, E: 499980, F: 600000 }, MGRS_Y = { JG: 6700000, JF: 6600040, HE: 6500020 };   // esquina noroeste de cada cuadrícula (19S)
const cajaMGRS = g => { const x = MGRS_X[g[3]], y = MGRS_Y[g[2] + g[4]]; return x && y ? [x, y - 109800, x + 109800, y] : null; };
const rutaS2 = id => { const m = id.match(/_19([A-Z])([A-Z]{2})_(\d{4})(\d{2})/); return `https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/19/${m[1]}/${m[2]}/${m[3]}/${+m[4]}/${id}/`; };
const BANDAS = { color: ["TCI"], ir: ["B11", "B08", "B03"], agua: ["B03", "B11", "SCL"] };
const esc = (v, a, b) => v <= a ? 0 : v >= b ? 255 : (v - a) / (b - a) * 255;

L.CapaS2 = L.GridLayer.extend({
  options: { maxNativeZoom: 14, minZoom: 7, maxZoom: 18, updateWhenIdle: true, keepBuffer: 1, attribution: "Sentinel-2: Copernicus (ESA)" },
  initialize(pasada, modo, o) { L.setOptions(this, o); this.p = pasada; this.modo = modo; this.on("tileunload", e => e.tile._ab && e.tile._ab.abort()); },
  createTile(c, listo) {
    const t = L.DomUtil.create("canvas", "leaflet-tile"), T = 256; t.width = t.height = T; t._ab = new AbortController();
    this._pintar(t, c, t._ab.signal).then(() => listo(null, t), e => listo(t._ab.signal.aborted ? null : e, t)); return t;
  },
  async _pintar(t, c, signal) {
    const T = 256, z = c.z, M = 8, gx = [], gy = [], P = 2 ** z; let caja = [1e9, 1e9, -1e9, -1e9];
    for (let i = 0; i <= M; i++) for (let j = 0; j <= M; j++) {
      const lon = (c.x + j / M) / P * 360 - 180, lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * (c.y + i / M) / P))) * 180 / Math.PI, [x, y] = utm(lat, lon);
      gx.push(x); gy.push(y); caja = [Math.min(caja[0], x), Math.min(caja[1], y), Math.max(caja[2], x), Math.max(caja[3], y)];
    }
    const res = (caja[2] - caja[0]) / T, X = new Float64Array(T * T), Y = new Float64Array(T * T), s = T / M;
    for (let f = 0; f < T; f++) { const v = (f + .5) / s, i = v | 0, a = v - i; for (let k = 0; k < T; k++) { const u = (k + .5) / s, j = u | 0, b = u - j, q = i * (M + 1) + j, w = q + M + 1;
      X[f * T + k] = (1 - a) * ((1 - b) * gx[q] + b * gx[q + 1]) + a * ((1 - b) * gx[w] + b * gx[w + 1]); Y[f * T + k] = (1 - a) * ((1 - b) * gy[q] + b * gy[q + 1]) + a * ((1 - b) * gy[w] + b * gy[w + 1]); } }
    const cx = t.getContext("2d"), im = cx.createImageData(T, T), o = im.data; let falta = T * T;
    for (const e of this.p.escenas) {
      const q = cajaMGRS(e.g); if (!q || q[0] > caja[2] || q[2] < caja[0] || q[1] > caja[3] || q[3] < caja[1]) continue;
      const b = await Promise.all(BANDAS[this.modo].map(n => COG.leer(rutaS2(e.id) + n + ".tif", caja, res, signal))); if (signal.aborted) return; if (b.some(v => !v)) continue;
      for (let k = 0, p = 0; k < T * T; k++, p += 4) {
        if (o[p + 3]) continue; const x = X[k], y = Y[k], i0 = b[0].en(x, y); if (i0 < 0) continue;
        if (this.modo === "color") {
          const r = b[0].d[0][i0], g = b[0].d[1][i0], a = b[0].d[2][i0]; if (!(r | g | a)) continue;
          o[p] = Math.min(255, r * 1.12); o[p + 1] = Math.min(255, g * 1.12); o[p + 2] = Math.min(255, a * 1.12);
        } else {
          const v0 = b[0].d[0][i0]; if (!v0) continue; const i1 = b[1].en(x, y), i2 = b[2].en(x, y); if (i1 < 0 || i2 < 0) continue; const v1 = b[1].d[0][i1], v2 = b[2].d[0][i2];
          if (this.modo === "ir") { o[p] = esc(v0, 300, 4200); o[p + 1] = esc(v1, 300, 4200); o[p + 2] = esc(v2, 200, 2600); }
          else { const mn = (v0 - v1) / Math.max(v0 + v1, 1), g = esc(v0, 200, 3600) * .75, nube = v2 === 3 || (v2 >= 8 && v2 <= 11);
            if (mn > 0 && !nube) { o[p] = 0; o[p + 1] = 200; o[p + 2] = 255; } else o[p] = o[p + 1] = o[p + 2] = nube ? Math.min(235, g + 60) : g; }
        }
        o[p + 3] = 255; falta--;
      }
      if (falta <= 0) break;
    }
    cx.putImageData(im, 0, 0);
  }
});

/* ---- agua observada: una fecha, o el cambio entre dos */
const AGUA = { mismo: [43, 111, 224], nuevo: [0, 229, 255], menos: [255, 150, 30], nov: [150, 150, 165] };
L.CapaAgua = L.GridLayer.extend({
  options: { maxZoom: 18, minZoom: 7, updateWhenIdle: true, keepBuffer: 1 },
  initialize(a, b, o) { L.setOptions(this, o); this.a = this._idx(a); this.b = b && this._idx(b); },
  _idx: d => d && { agua: geojsonvt(d.agua, { maxZoom: 16, indexMaxZoom: 9, tolerance: 2, buffer: 64 }), nov: d.nov && d.nov.features.length ? geojsonvt(d.nov, { maxZoom: 13, indexMaxZoom: 8, tolerance: 3 }) : null },
  _ruta(cx, idx, c, lineas) {
    const dz = Math.max(0, c.z - (idx.options.maxZoom)), t = idx.getTile(c.z - dz, c.x >> dz, c.y >> dz); cx.beginPath(); if (!t) return false;
    const e = 256 * 2 ** dz / 4096, ox = (c.x % 2 ** dz) * 256, oy = (c.y % 2 ** dz) * 256; let n = 0;
    for (const f of t.features) { if ((f.type === 2) !== lineas || f.type === 1) continue; n++; for (const r of f.geometry) { r.forEach((p, i) => cx[i ? "lineTo" : "moveTo"](p[0] * e - ox, p[1] * e - oy)); if (!lineas) cx.closePath(); } }
    return n;
  },
  createTile(c) {
    const t = L.DomUtil.create("canvas", "leaflet-tile"), T = 256; t.width = t.height = T; const cx = t.getContext("2d");
    if (!this.b) {
      if (this.a.nov && this._ruta(cx, this.a.nov, c, false)) { cx.fillStyle = trama(cx); cx.fill("evenodd"); }
      if (this._ruta(cx, this.a.agua, c, false)) { cx.fillStyle = `rgba(0,200,255,${c.z < 11 ? .85 : .5})`; cx.fill("evenodd"); cx.strokeStyle = "#00e5ff"; cx.lineWidth = c.z < 11 ? 1.6 : 1.2; cx.stroke(); }
      if (this._ruta(cx, this.a.agua, c, true)) { cx.setLineDash([3, 5]); cx.lineCap = "round"; cx.lineWidth = 2; cx.strokeStyle = "#00e5ff"; cx.stroke(); }
      return t;
    }
    const m = idx => { const k = document.createElement("canvas"); k.width = k.height = T; const x = k.getContext("2d", { willReadFrequently: true }); if (idx.nov && this._ruta(x, idx.nov, c, false)) { x.fillStyle = "#0f0"; x.fill("evenodd"); }
      if (this._ruta(x, idx.agua, c, false)) { x.fillStyle = "#f00"; x.fill("evenodd"); if (c.z < 12) { x.strokeStyle = "#f00"; x.lineWidth = 1; x.stroke(); } } return x.getImageData(0, 0, T, T).data; };
    const A = m(this.a), B = m(this.b), im = cx.createImageData(T, T), o = im.data;
    for (let p = 0; p < o.length; p += 4) {
      const a = A[p] > 127, b = B[p] > 127, na = A[p + 1] > 127, nb = B[p + 1] > 127; let k = null, al = 210;
      if (na || nb) { if (((p >> 2) + (p >> 10)) % 7 < 2) { k = AGUA.nov; al = 150; } } else if (a && b) k = AGUA.mismo; else if (b) k = AGUA.nuevo; else if (a) k = AGUA.menos;
      if (k) { o[p] = k[0]; o[p + 1] = k[1]; o[p + 2] = k[2]; o[p + 3] = al; }
    }
    cx.putImageData(im, 0, 0); return t;
  }
});
let _trama; function trama(cx) { if (!_trama) { _trama = document.createElement("canvas"); _trama.width = _trama.height = 8; const x = _trama.getContext("2d"); x.strokeStyle = "rgba(235,235,245,.42)"; x.lineWidth = 1.2; x.beginPath(); x.moveTo(-1, 9); x.lineTo(9, -1); x.stroke(); } return cx.createPattern(_trama, "repeat"); }
