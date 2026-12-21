# -*- coding: utf-8 -*-
"""Visor web · paso 1: rásters coloreados (RGBA) en Web Mercator, listos para teselar con gdal2tiles.
   python 1_rasters_color.py [capa ...]      -> WEB_BUILD\<capa>.tif
Capas: profundidad Iber 125/200/250/300/600 m³/s y HEC-RAS 200 y 600, río Calingasta (Iber, escenarios asociados a La Plateada y
deshielos de 25 y 100 años; HEC-RAS 600), peligrosidad ARR 2019 (H1–H6), imágenes Sentinel-2 en color natural
(recortadas al valle) y mapas de comparación modelo–satélite del 13/11/2026 (Rev. 1 y Rev. 2) y del 8/12/2026 (pico de diciembre)."""
import os, sys, io, numpy as np, rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from scipy import ndimage as ndi
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
B = r"E:\DAMS\RIO_LOS_PATOS"; Q = B + r"\ENTREGA\QGIS\datos"; S2 = B + r"\SATELITE\S2"; OUT = B + r"\WEB_BUILD"
os.makedirs(OUT, exist_ok=True)

PROF = [(0.05, "#cfeeff"), (0.3, "#7ccaf5"), (0.6, "#2b8fd6"), (1.2, "#0b4fa8"), (2.5, "#061f5c")]
PELI = ["#f4de29", "#fa9e0f", "#ed540a", "#d1190a", "#8c0519", "#40001f"]
COMP = {1: "#1a59d9", 2: "#e61a1a", 3: "#ffa600"}
hx = lambda c: np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32)

def rampa(h):
    v = np.nan_to_num(h, nan=0.0); x = [p for p, _ in PROF]; C = np.array([hx(c) for _, c in PROF])
    rgb = np.stack([np.interp(v, x, C[:, k]) for k in range(3)]).astype(np.uint8)
    a = np.where(v > 0.05, 235, 0).astype(np.uint8); return np.concatenate([rgb, a[None]])

def paleta(cl, pal):
    out = np.zeros((4,) + cl.shape, np.uint8)
    for k, c in pal.items():
        m = cl == k; out[:3, m] = hx(c)[:, None]; out[3, m] = 230
    return out

def a_mercator(src, banda_fn, nombre, rs=Resampling.nearest, dst_nodata=None):
    """Reproyecta las bandas crudas a EPSG:3857 y recién después colorea (así no se mezclan clases)."""
    with rasterio.open(src) as s:
        T, W, H = calculate_default_transform(s.crs, "EPSG:3857", s.width, s.height, *s.bounds)
        arr = np.full((s.count, H, W), dst_nodata if dst_nodata is not None else 0, s.dtypes[0])
        for b in range(s.count):
            reproject(rasterio.band(s, b + 1), arr[b], src_transform=s.transform, src_crs=s.crs, dst_transform=T, dst_crs="EPSG:3857",
                      src_nodata=s.nodata, dst_nodata=dst_nodata if dst_nodata is not None else 0, resampling=rs)
    rgba = banda_fn(arr)
    prof = dict(driver="GTiff", width=W, height=H, count=4, dtype="uint8", crs="EPSG:3857", transform=T, compress="deflate",
                tiled=True, photometric="RGB", alpha="YES")
    with rasterio.open(os.path.join(OUT, nombre + ".tif"), "w", **prof) as d: d.write(rgba)
    print("%-22s %d×%d  (%.0f %% con dato)" % (nombre, W, H, 100 * (rgba[3] > 0).mean()))

def s2_color(fecha, ir=False):
    """Sentinel-2 en color natural recortado al valle + 1 km (el resto del recuadro no hace falta en el visor)."""
    V = np.load(B + r"\SATELITE\valle10.npy").copy()
    # + dominio del río Calingasta (grilla de 10 m propia, se lleva a la del satélite)
    import json as _j
    g = _j.load(open(B + r"\CALINGASTA\grilla.json")); dc = np.load(B + r"\CALINGASTA\dominio.npy")
    di, dj = int(round((6551010 - g["Y1"]) / 10)), int(round((g["X0"] - 2370345) / 10))
    a0, b0 = max(di, 0), max(dj, 0); a1, b1 = min(di + dc.shape[0], V.shape[0]), min(dj + dc.shape[1], V.shape[1])
    V[a0:a1, b0:b1] |= dc[a0 - di:a1 - di, b0 - dj:b1 - dj]
    lejos = ndi.distance_transform_edt(~V) > 100                              # celdas de 10 m: 1 km
    # color natural desde la escena completa (el color de sat_exportar.py viene recortado al valle de Los Patos y deja afuera el río Calingasta)
    with rasterio.open(os.path.join(B, "SATELITE", "S2", "s2_%s.tif" % fecha)) as s:
        ii = np.nonzero((~lejos).any(1))[0]; jj = np.nonzero((~lejos).any(0))[0]
        win = rasterio.windows.Window(jj[0], ii[0], jj[-1] + 1 - jj[0], ii[-1] + 1 - ii[0])
        R = s.read((5, 4, 2) if ir else (3, 2, 1), window=win).astype(np.float32) * 1e-4; Tw = s.window_transform(win)
    if ir:   # falso color B11 / B08 / B03 (igual que Ullum → Encón): agua azul oscuro, vegetación verde, grava rosada
        A = np.stack([np.clip((R[k] - lo) / (hi - lo), 0, 1) * 254 + 1 for k, (lo, hi) in enumerate([(.03, .45), (.03, .45), (.02, .26)])]).astype(np.uint8)
    else: A = (np.clip(R / 0.32, 0, 1) ** 0.85 * 254 + 1).astype(np.uint8)
    A[:, R[0] <= 0] = 0
    A[:, lejos[ii[0]:ii[-1] + 1, jj[0]:jj[-1] + 1]] = 0; del R
    prof = dict(driver="GTiff", width=A.shape[2], height=A.shape[1], count=3, dtype="uint8", crs="EPSG:5344", transform=Tw, nodata=0, tiled=True)
    tmp = os.path.join(OUT, "_s2_%s_rec.tif" % fecha)
    with rasterio.open(tmp, "w", **dict(prof, compress="deflate")) as d: d.write(A)
    def fn(a):
        al = np.where(a.max(0) > 0, 255, 0).astype(np.uint8); return np.concatenate([a.astype(np.uint8), al[None]])
    a_mercator(tmp, fn, ("ir_%s" if ir else "s2_%s") % fecha, rs=Resampling.bilinear); os.remove(tmp)

def fus(q, nom, orig):
    """ráster del modelo conjunto Los Patos + Calingasta si existe (CONJUNTO/fusion.py)"""
    p = os.path.join(B, "CONJUNTO", "fusion", q, nom); return p if os.path.exists(p) else orig
CAPAS = {}
for q in ("125", "200", "250", "300"):
    CAPAS["prof_%s" % q] = (lambda q=q: a_mercator(fus(q, "hmax_15m.tif", os.path.join(Q, "iber_%s_hmax_15m.tif" % q)), lambda a: rampa(np.where(a[0] < -1, 0, a[0])), "prof_%s" % q, dst_nodata=-9999.0))
    CAPAS["peli_%s" % q] = (lambda q=q: a_mercator(fus(q, "peligro_15m.tif", os.path.join(Q, "iber_%s_peligro_15m.tif" % q)), lambda a: paleta(a[0], {k + 1: c for k, c in enumerate(PELI)}), "peli_%s" % q))
CAPAS["prof_600"] = lambda: a_mercator(fus("600", "hmax_15m.tif", B + r"\IBER\q600_v5\post\hmax_15m.tif"), lambda a: rampa(np.where(a[0] < -1, 0, a[0])), "prof_600", dst_nodata=-9999.0)
CAPAS["peli_600"] = lambda: a_mercator(fus("600", "peligro_15m.tif", B + r"\IBER\q600_v5\post\peligro_15m.tif"), lambda a: paleta(a[0], {k + 1: c for k, c in enumerate(PELI)}), "peli_600")
CAPAS["prof_hecras_600"] = lambda: a_mercator(B + r"\HECRAS_600\post\hmax_15m.tif", lambda a: rampa(np.where(a[0] < -1, 0, a[0])), "prof_hecras_600", dst_nodata=-9999.0)
C = B + r"\CALINGASTA"
for k, run in (("125", "c125"), ("200", "c200"), ("250", "c250"), ("300", "c300"), ("600", "c600"), ("d025", "d025"), ("d100", "d100")):
    CAPAS["cal_prof_%s" % k] = (lambda k=k, r=run: a_mercator(fus(k, "cal_hmax_10m.tif", os.path.join(C, r, "post", "hmax_10m.tif")), lambda a: rampa(np.where(a[0] < -1, 0, a[0])), "cal_prof_%s" % k, dst_nodata=-9999.0))
    CAPAS["cal_peli_%s" % k] = (lambda k=k, r=run: a_mercator(fus(k, "cal_peligro_10m.tif", os.path.join(C, r, "post", "peligro_10m.tif")), lambda a: paleta(a[0], {i + 1: c for i, c in enumerate(PELI)}), "cal_peli_%s" % k))
CAPAS["cal_prof_hecras_600"] = lambda: a_mercator(os.path.join(C, "HECRAS", "post", "hmax_10m.tif"), lambda a: rampa(np.where(a[0] < -1, 0, a[0])), "cal_prof_hecras_600", dst_nodata=-9999.0)
CAPAS["prof_hecras_200"] = lambda: a_mercator(os.path.join(Q, "hecras_200_hmax_15m.tif"), lambda a: rampa(np.where(a[0] < -1, 0, a[0])), "prof_hecras_200", dst_nodata=-9999.0)
for f in ("20260502", "20261108", "20261113", "20261208", "20261213", "20261215", "20261217"):
    CAPAS["s2_%s" % f] = (lambda f=f: s2_color(f))
    CAPAS["ir_%s" % f] = (lambda f=f: s2_color(f, ir=True))
for fecha, corrida, nom in (("20261113", "v4_n035", "comp_rev1_200"), ("20261113", "v5_n035", "comp_rev2_200"), ("20261113", "q125_v5", "comp_rev2_125"),
                           ("20261208", "v5_n035", "comp_dic_200"), ("20261208", "q300_v5", "comp_dic_300"), ("20261208", "q600_v5", "comp_dic_600")):   # 8/12: día siguiente al pico de diciembre
    CAPAS[nom] = (lambda f=fecha, c=corrida, n=nom: a_mercator(os.path.join(S2, "comp_%s_%s.tif" % (f, c)), lambda a: paleta(a[0], COMP), n))

for k in (sys.argv[1:] or CAPAS): CAPAS[k]()
