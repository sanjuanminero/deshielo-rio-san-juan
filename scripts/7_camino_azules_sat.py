# -*- coding: utf-8 -*-
r"""Visor web · paso 7: agua de Sentinel-2 a lo largo del camino a Los Azules, de la villa de Calingasta al km 80
-> WEB\datos\azc_agua_sat_AAAAMMDD.geojson (manchas + hilos) y azc_resumen.json

El paso 4 detecta el agua sólo en la grilla del modelo del río Calingasta (hasta ~400 m de su eje, km 0 a ~73 del camino).
Acá se usa una franja de 600 m a cada lado del camino, de la villa al km 80, con el fondo del valle tomado del MDT Copernicus
(altura sobre el punto más bajo en 400 m) y el mismo criterio de agua que SATELITE\s2_agua2.py. Lo que ya cubre el paso 4
no se repite. Uso: python 7_camino_azules_sat.py [AAAAMMDD ...]   (sin fechas: todas las de SATELITE\S2)"""
import sys as _sy, os as _os; _sy.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import contorno as CT
import os, sys, io, json, glob, numpy as np, rasterio
from rasterio.windows import Window
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from pyproj import Transformer
from shapely.geometry import mapping
from shapely.ops import transform as stransform
B = r"E:\DAMS\RIO_LOS_PATOS"; SAT = B + r"\SATELITE"; C = B + r"\CALINGASTA"; OUT = B + r"\WEB\datos"
sys.path.insert(0, SAT); _stdout = sys.stdout
from s2_agua2 import umbral_mezcla, umbral_fraccion, OSCURO, PISO
sys.stdout = io.TextIOWrapper(open(1, "wb", closefd=False), encoding="utf-8", line_buffering=True)
KM_FIN, ANCHO, RELH = 80.0, 600.0, 6.0
a84 = Transformer.from_crs(5344, 4326, always_xy=True)
def geo84(g, tol=0.0):
    g = stransform(lambda x, y, z=None: a84.transform(x, y), g if not tol else g.simplify(tol, preserve_topology=True))
    def rnd(c): return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(float(c[0]), 5), round(float(c[1]), 5)]
    m = mapping(g); return {"type": m["type"], "coordinates": rnd(m["coordinates"])}

# ---------------------------------------------------------------- franja del camino en la grilla de Sentinel-2 (10 m)
tr = json.load(open(B + r"\AZULES\traza_acceso.json")); E, N = np.array(tr["E"]), np.array(tr["N"])
L = np.r_[0, np.cumsum(np.hypot(np.diff(E), np.diff(N)))]; KM = (L[-1] - L) / 1000          # km 0 en la villa
s = np.arange(0, L[-1], 5.0); Ed, Nd, Kd = np.interp(s, L, E), np.interp(s, L, N), np.interp(s, L, KM)
sel = Kd <= KM_FIN + 1; Ed, Nd, Kd = Ed[sel], Nd[sel], Kd[sel]
f0 = sorted(glob.glob(SAT + r"\S2\s2_????????.tif"))[0]
with rasterio.open(f0) as s0: T0 = s0.transform; H0, W0 = s0.height, s0.width
c0 = int((Ed.min() - ANCHO - 200 - T0.c) // 10); c1 = int((Ed.max() + ANCHO + 200 - T0.c) // 10) + 1
r0 = max(int((T0.f - Nd.max() - ANCHO - 200) // 10), 0); r1 = min(int((T0.f - Nd.min() + ANCHO + 200) // 10) + 1, H0)
WIN = Window(c0, r0, c1 - c0, r1 - r0); T = rasterio.windows.transform(WIN, T0); SH = (r1 - r0, c1 - c0)
ii = ((T.f - Nd) / 10).astype(int); jj = ((Ed - T.c) / 10).astype(int); ok = (ii >= 0) & (jj >= 0) & (ii < SH[0]) & (jj < SH[1])
cam = np.zeros(SH, bool); cam[ii[ok], jj[ok]] = True
kmc = np.zeros(SH, np.float32); kmc[ii[ok], jj[ok]] = Kd[ok]
D, (iy, ix) = ndi.distance_transform_edt(~cam, return_indices=True); D *= 10; PKr = kmc[iy, ix]; del iy, ix
Z = np.zeros(SH, np.float32)
with rasterio.open(B + r"\MDE\cop_dtm_15m.tif") as r:
    reproject(rasterio.band(r, 1), Z, dst_transform=T, dst_crs="EPSG:5344", src_nodata=r.nodata, dst_nodata=np.nan, resampling=Resampling.bilinear)
Z = np.where(np.isfinite(Z) & (Z > 0), Z, np.nan)
RH = Z - ndi.minimum_filter(np.nan_to_num(Z, nan=9999), size=21)       # altura sobre lo más bajo en 200 m
FR = (D <= ANCHO) & (PKr <= KM_FIN) & np.isfinite(RH)
V = FR & (RH <= RELH)
# lo que ya cubre el paso 4 (grilla del río Calingasta, hasta 400 m de su eje)
GR = json.load(open(C + r"\grilla.json")); Tc = from_origin(GR["X0"], GR["Y1"], 10, 10)
DC = np.full(SH, np.inf, np.float32)
reproject(np.load(C + r"\dist_eje.npy").astype(np.float32), DC, src_transform=Tc, src_crs="EPSG:5344", dst_transform=T, dst_crs="EPSG:5344",
          dst_nodata=np.inf, resampling=Resampling.nearest)
YA = DC <= 400
print("franja: %d×%d px, fondo de valle %.1f km² (%.1f km² ya en el paso 4)" % (SH[1], SH[0], V.sum() * 1e-4, (V & YA).sum() * 1e-4))

def detectar(f):
    fe = os.path.basename(f)[3:11]
    with rasterio.open(f) as s: A = s.read((2, 4, 5, 6), window=WIN)
    G, NIR, SW, scl = A[0] * 1e-4, A[1] * 1e-4, A[2] * 1e-4, A[3]; nodat = A[0] == 0
    mn = (G - SW) / np.maximum(G + SW, 1e-4)
    nieve = ((mn > 0.3) & (G > 0.22)) | (scl == 11)
    fs = SAT + r"\S2\sombra_%s.npy" % fe
    som = np.load(fs, mmap_mode="r")[r0:r1, c0:c1].astype(bool) if os.path.exists(fs) else np.zeros(SH, bool)
    malo = nodat | np.isin(scl, (3, 8, 9, 10)) | nieve | som
    zona = V & ~malo
    vis = float(zona.sum() / max(V.sum(), 1))
    res = dict(visible=round(vis, 2), km2=0.0, km_max=None, bandas={})
    for k in range(0, int(KM_FIN), 10):
        b = V & (PKr >= k) & (PKr < k + 10); res["bandas"]["%d-%d" % (k, k + 10)] = round(float((b & ~malo).sum() / max(b.sum(), 1)), 2)
    xs = []
    tm = umbral_mezcla(G, SW, mn, zona)[0] if zona.sum() > 1000 else None
    if tm is not None:
        oscuro = (G + NIR) < OSCURO
        w = (mn > tm) & zona & ~oscuro
        t25 = umbral_fraccion(G, SW, mn, zona, 0.25)
        if t25 is not None:
            deb = (mn > max(t25, PISO)) & zona & ~oscuro; lab, n = ndi.label(deb | w, structure=np.ones((3, 3)))
            sem = np.zeros(n + 1, bool); sem[np.unique(lab[w])] = True; sem[0] = False; w = w | (sem[lab] & deb)
        lab, n = ndi.label(w, structure=np.ones((3, 3)))
        if n:      # sólo manchas que tocan el fondo del cauce (≤ 1,5 m sobre lo más bajo) y de 3 píxeles o más
            tam = np.bincount(lab.ravel()); baja = np.zeros(n + 1, bool); baja[np.unique(lab[w & (RH <= 1.5)])] = True; baja[0] = False
            w = baja[lab] & (tam >= 3)[lab]
        res["km2"] = round(float((w & ~YA).sum()) * 1e-4, 3); res["km2_franja"] = round(float(w.sum()) * 1e-4, 3)
        res["km_max"] = round(float(PKr[w].max()), 1) if w.any() else None
        wc = CT.cerrar(w, px_m=10.0)
        for pg in CT.poligonos(wc & ~YA, T):
            xs.append({"type": "Feature", "geometry": geo84(pg, 4), "properties": {"ha": round(pg.area / 1e4, 2)}})
        if w.sum() >= 50:
            inv = ~T
            for ln in CT.hilos(wc, PKr * 1000, D, RH, T, pk_fin=float(PKr[w].max()) * 1000, dmax=ANCHO):
                px = [inv * ln.interpolate(d).coords[0] for d in np.linspace(0, ln.length, max(int(ln.length / 10), 2))]
                cel = [(min(max(int(r), 0), SH[0] - 1), min(max(int(c), 0), SH[1] - 1)) for c, r in px]
                if np.mean([not malo[r, c] for r, c in cel]) >= 0.9 and np.mean([YA[r, c] for r, c in cel]) < 0.5:
                    xs.append({"type": "Feature", "geometry": geo84(ln, 4), "properties": {"hilo": 1}})
    json.dump({"type": "FeatureCollection", "features": xs}, open(os.path.join(OUT, "azc_agua_sat_%s.geojson" % fe), "w", encoding="utf-8"), separators=(",", ":"))
    print("  %s: visible %3.0f %% · agua %.2f km² fuera del paso 4 (%.2f en la franja) · hasta el km %s · %d manchas, %d hilos · visible por tramo %s" % (
        fe, 100 * vis, res["km2"], res.get("km2_franja", 0), res["km_max"], sum(1 for x in xs if "ha" in x["properties"]), sum(1 for x in xs if "hilo" in x["properties"]),
        " ".join("%s:%.0f" % (k, 100 * v) for k, v in res["bandas"].items())))
    return fe, res

fechas = sys.argv[1:]
fs = [f for f in sorted(glob.glob(SAT + r"\S2\s2_????????.tif")) if not fechas or os.path.basename(f)[3:11] in fechas]
fr = os.path.join(OUT, "azc_resumen.json"); RES = json.load(open(fr, encoding="utf-8")) if os.path.exists(fr) else {}
RES.setdefault("fechas", {})
for f in fs:
    fe, r = detectar(f); RES["fechas"][fe] = r
RES.update(km_fin=KM_FIN, ancho_m=ANCHO)
json.dump(RES, open(fr, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("azc_resumen.json")
