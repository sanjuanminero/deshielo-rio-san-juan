# -*- coding: utf-8 -*-
r"""Visor web · paso 4: río Calingasta y camino de acceso a Los Azules -> WEB\datos\cal_*.geojson y cal_resumen.json
  - por escenario (asociados a La Plateada 125/200/250/300/600 m³/s y deshielos de 25 y 100 años del estudio AZU01):
    tramos del camino (huella villa de Calingasta → Los Azules) con agua encima, calles y construcciones de la villa junto al río
    Calingasta, cultivos con agua, peligrosidad;
  - traza del camino (sólo la huella: sin rasante, obras ni planos del proyecto) con mojones cada 10 km;
  - cauces que cruza el camino por encima del tramo modelado, con el caudal de cada escenario;
  - agua de Sentinel-2 junto al río Calingasta en las 15 fechas y comprobación modelo–satélite (13/11, 8/12, 15/12);
  - contraste con HEC-RAS (600)."""
import sys as _sy, os as _os; _sy.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import contorno as CT
import os, sys, io, json, glob, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio import features
from scipy import ndimage as ndi
from pyproj import Transformer
from shapely.geometry import shape, mapping, LineString
from shapely.ops import transform as stransform
sys.stdout = io.TextIOWrapper(open(1, "wb", closefd=False), encoding="utf-8", line_buffering=True)
B = r"E:\DAMS\RIO_LOS_PATOS"; C = B + r"\CALINGASTA"; SAT = B + r"\SATELITE"; OUT = B + r"\WEB\datos"
RUNS = {"125": "c125", "200": "c200", "250": "c250", "300": "c300", "600": "c600", "d025": "d025", "d100": "d100"}
RUNS = {k: v for k, v in RUNS.items() if os.path.exists(os.path.join(C, v, "post", "_resumen.json"))}
print("corridas:", ", ".join(RUNS))
a84 = Transformer.from_crs(5344, 4326, always_xy=True); de84 = Transformer.from_crs(4326, 5344, always_xy=True)
r5 = lambda v: round(float(v), 5)
def guardar(nombre, feats):
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(OUT, nombre), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("  %-34s %5d elementos · %6.0f kB" % (nombre, len(feats), os.path.getsize(os.path.join(OUT, nombre)) / 1024))
def geo84(g, tol=0.0):
    g = stransform(lambda x, y, z=None: a84.transform(x, y), g if not tol else g.simplify(tol, preserve_topology=True))
    def rnd(c): return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [r5(c[0]), r5(c[1])]
    m = mapping(g); return {"type": m["type"], "coordinates": rnd(m["coordinates"])}
clase_h = lambda h: 1 if h < 0.3 else (2 if h < 1.0 else 3)
GR = json.load(open(C + r"\grilla.json")); X0, Y1, NX, NY = GR["X0"], GR["Y1"], GR["nx"], GR["ny"]
from rasterio.transform import from_origin
T = from_origin(X0, Y1, 10, 10)
DOM = np.load(C + r"\dominio.npy"); PK = np.load(C + r"\pk_celda.npy") / 1000; DIST = np.load(C + r"\dist_eje.npy"); HAND = np.load(C + r"\hand.npy")
COB = np.zeros((NY, NX), np.uint8)
with rasterio.open(B + r"\INSUMOS\WORLDCOVER\ESA_WorldCover_10m_2021_v200_S33W072_Map.tif") as s:
    reproject(rasterio.band(s, 1), COB, dst_transform=T, dst_crs="EPSG:5344", resampling=Resampling.nearest)
def hmax(path):
    h = np.zeros((NY, NX), np.float32)
    with rasterio.open(path) as s: reproject(rasterio.band(s, 1), h, dst_transform=T, dst_crs="EPSG:5344", src_nodata=s.nodata, dst_nodata=0, resampling=Resampling.nearest)
    return np.nan_to_num(h)
ij = lambda E, N: (int((Y1 - N) / 10), int((E - X0) / 10))
def h_en(H, pts):
    ii = ((Y1 - pts[:, 1]) / 10).astype(int); jj = ((pts[:, 0] - X0) / 10).astype(int)
    v = (ii >= 0) & (jj >= 0) & (ii < NY) & (jj < NX); h = np.zeros(len(pts), np.float32); h[v] = H[ii[v], jj[v]]; return h
def muestreo(xy, paso=5.0):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; s = np.arange(0, L[-1] + 1e-6, paso)
    return np.column_stack([np.interp(s, L, xy[:, 0]), np.interp(s, L, xy[:, 1])]), s
def corridas(m, hueco=4):
    if not m.any(): return []
    m = m.copy(); idx = np.flatnonzero(m)
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= hueco + 1: m[a:b] = True
    d = np.diff(np.r_[0, m.astype(int), 0]); return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))
# ---------------------------------------------------------------- vías y edificios de OpenStreetMap dentro de la grilla
osm = json.load(open(SAT + r"\EXPO\osm_expo.json", encoding="utf-8"))["elements"]
NOMBRE_CLASE = {"primary": "ruta", "secondary": "ruta", "tertiary": "calle/camino", "unclassified": "calle/camino", "residential": "calle",
                "track": "huella", "service": "acceso", "living_street": "calle"}
VIAS, EDIF = [], []
for e in osm:
    t = e.get("tags", {})
    if "geometry" not in e: continue
    xy = np.array([de84.transform(g["lon"], g["lat"]) for g in e["geometry"]])
    if not ((xy[:, 0] > X0).any() and (xy[:, 0] < X0 + NX * 10).any() and (xy[:, 1] < Y1).any() and (xy[:, 1] > Y1 - NY * 10).any()): continue
    if "highway" in t and t["highway"] not in ("footway", "path", "cycleway", "steps") and len(xy) > 1:
        VIAS.append((t.get("name") or t.get("ref") or "", NOMBRE_CLASE.get(t["highway"], t["highway"]), xy))
    elif "building" in t: EDIF.append(xy.mean(0))
EDIF = np.array(EDIF)
print("OSM en la grilla del río Calingasta: %d vías · %d construcciones" % (len(VIAS), len(EDIF)))
# ---------------------------------------------------------------- traza del camino (km 0 en la villa)
t_ = json.load(open(B + r"\AZULES\traza_acceso.json")); P = np.c_[t_["E"], t_["N"]]
if P[0, 0] < P[-1, 0]: P = P[::-1]
Lc = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
guardar("cal_camino_traza.geojson", [{"type": "Feature", "geometry": geo84(LineString(P), 3), "properties": {"km_total": round(Lc[-1] / 1000, 1)}}])
guardar("cal_camino_km.geojson", [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r5(v) for v in a84.transform(np.interp(k * 1000, Lc, P[:, 0]), np.interp(k * 1000, Lc, P[:, 1]))]},
                                   "properties": {"km": int(k)}} for k in range(0, int(Lc[-1] / 1000) + 1, 10)])
(lo0, la0), (lo1, la1) = a84.transform(P[:, 0].min(), P[:, 1].min()), a84.transform(P[:, 0].max(), P[:, 1].max())
RES = {"camino": dict(km_total=round(Lc[-1] / 1000, 1), bbox=[r5(la0), r5(lo0), r5(la1), r5(lo1)]), "escenarios": {}}
gx = np.array(GR["eje"]["E"]); gy = np.array(GR["eje"]["N"])
(lo0, la0), (lo1, la1) = a84.transform(gx.min() - 1500, gy.min() - 1500), a84.transform(gx.max() + 1500, gy.max() + 1500); RES["bbox_rio"] = [r5(la0), r5(lo0), r5(la1), r5(lo1)]
# villa de Calingasta: construcciones de OSM al este de 2.455.000 (entre el río Calingasta y Los Patos)
VILLA = (EDIF[:, 0] > 2455000) if len(EDIF) else np.zeros(0, bool)
cx, cy = EDIF[VILLA].mean(0); RES["villa_centro"] = [r5(v) for v in a84.transform(cx, cy)[::-1]]
# ---------------------------------------------------------------- escenarios
for k, run in RUNS.items():
    R = json.load(open(os.path.join(C, run, "post", "_resumen.json"), encoding="utf-8"))
    fu = os.path.join(B, "CONJUNTO", "fusion", k); cj = os.path.exists(os.path.join(fu, "cal_hmax_10m.tif"))
    if cj: fz = json.load(open(os.path.join(fu, "_resumen.json"), encoding="utf-8")); R["area_mojada_km2"], R["area_30_km2"], R["peligro_km2"] = fz["cal_area_km2"], fz["cal_area_30_km2"], fz["cal_peligro_km2"]
    H = hmax(os.path.join(fu, "cal_hmax_10m.tif") if cj else os.path.join(C, run, "post", "hmax_10m.tif")); W = H > 0.05
    cam = dict(np.load(os.path.join(C, run, "post", "camino.npz"))); s = cam["s"]
    if cj:                                                   # camino sobre el ráster conjunto, igual que post_cal (máximo a ±10 m)
        PX = np.c_[cam["x"], cam["y"]]; h2 = h_en(ndi.maximum_filter(H, size=3), PX); c2 = h_en(ndi.maximum_filter(hmax(os.path.join(fu, "cal_peligro_10m.tif")), size=3), PX).astype(np.uint8)
        print("  camino: %.2f km con agua antes, %.2f con el modelo conjunto" % ((cam["h"] > .05).sum() * .005, (h2 > .05).sum() * .005)); cam["h"], cam["c"] = h2, c2
    h = cam["h"]
    feats, tramos = [], []
    for a, b in corridas(h > 0.05, hueco=11):
        L = (b - a) * 5.0
        if L < 15: continue
        hm = float(h[a:b].max()); pel = int(cam["c"][a:b].max())
        feats.append({"type": "Feature", "geometry": geo84(LineString(np.c_[cam["x"][a:min(b + 1, len(h))], cam["y"][a:min(b + 1, len(h))]])),
                      "properties": dict(via="Camino a Los Azules km %.1f" % (s[(a + b) // 2] / 1000), clase="camino a Los Azules", zona="azules", largo_m=round(L), h_max=round(hm, 2), cls=clase_h(hm), peligro=pel)})
        if L >= 100: tramos.append(dict(km_ini=round(s[a] / 1000, 2), km_fin=round(s[b - 1] / 1000, 2), largo_m=round(L), h_max=round(hm, 2), peligro=pel))
    # calles de la villa y otras vías de OSM con agua del río Calingasta
    vias = {}; cm = c30 = 0.0
    for nom, cl, xy in VIAS:
        pts, _ = muestreo(xy); hv = h_en(H, pts)
        for a, b in corridas(hv > 0.05):
            L = (b - a) * 5.0
            if L < 15: continue
            hm = float(hv[a:b].max()); cm += float((hv[a:b] > 0.05).sum() * 5); c30 += float((hv[a:b] > 0.3).sum() * 5)
            kk = nom or "(sin nombre: %s)" % cl; vias[kk] = vias.get(kk, 0) + L
            feats.append({"type": "Feature", "geometry": geo84(LineString(pts[a:min(b + 1, len(pts))])),
                          "properties": dict(via=nom or cl, clase=cl, zona="rio_calingasta", largo_m=round(L), h_max=round(hm, 2), cls=clase_h(hm))})
    guardar("cal_caminos_%s.geojson" % k, feats)
    D = ndi.distance_transform_edt(~W) * 10; Hd = ndi.maximum_filter(H, size=9); ef = []; e50 = emo = ev50 = 0
    for (E_, N_), en_villa in zip(EDIF, VILLA):
        i, j = ij(E_, N_)
        if not (0 <= i < NY and 0 <= j < NX) or D[i, j] > 50: continue
        e50 += 1; emo += int(D[i, j] == 0); ev50 += int(en_villa)
        ef.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r5(v) for v in a84.transform(E_, N_)]},
                   "properties": dict(zona="rio_calingasta", agua_a_m=round(float(D[i, j])), h_cerca=round(float(Hd[i, j]), 2), barrio="")})
    guardar("cal_edificios_%s.geojson" % k, [f for f in ef if f["properties"]["agua_a_m"] == 0])
    RES["escenarios"][k] = dict(corrida=run, escenario=R["escenario"], q_junta=round(R["q_junta_pedido"], 1), q_salida=round(R.get("q_salida", float("nan")), 1),
                                area_km2=round(R["area_mojada_km2"], 2), area_30_km2=round(R["area_30_km2"], 2), peligro_km2={a: round(v, 2) for a, v in R["peligro_km2"].items()},
                                camino=dict(km_agua=round(float((h > 0.05).sum() * 5 / 1000), 1), km_30=round(float((h > 0.3).sum() * 5 / 1000), 1),
                                            km_modelado=[R["camino"]["km_modelado_ini"], R["camino"]["km_modelado_fin"]], tramos=tramos,
                                            km_h5=round(float(((h > 0.05) & (cam["c"] >= 5)).sum() * 5 / 1000), 1)),
                                edificios_50m=e50, edificios_mojados=emo, edificios_villa_50m=ev50,
                                calles_km=round(cm / 1000, 2), calles_30_km=round(c30 / 1000, 2), vias=sorted([[a, round(v)] for a, v in vias.items() if v >= 30], key=lambda x: -x[1])[:10],
                                cultivos_ha=round(float((W & (COB == 40)).sum()) * 0.01, 1))
    e = RES["escenarios"][k]
    print("== %-5s %-34s junta %.1f m³/s · %.2f km² · camino %.1f km (%.1f > 30 cm, %d tramos ≥ 100 m) · construcciones < 50 m %d (villa %d) · calles %.2f km · cultivos %.1f ha" % (
        k, e["escenario"], e["q_junta"], e["area_km2"], e["camino"]["km_agua"], e["camino"]["km_30"], len(tramos), e50, ev50, e["calles_km"], e["cultivos_ha"]))
# caudales por aporte (de la corrida de 600) para la tabla de la tarjeta
MOD = json.loads(open(os.path.join(C, RUNS.get("600", list(RUNS.values())[0]), "_modelo.json"), "rb").read().decode("utf-8", errors="replace"))
RES["q_unitario_600"] = MOD["q_unitario"]
# ---------------------------------------------------------------- cauces que cruza el camino por encima del tramo modelado
CR = json.load(open(C + r"\cruces_camino.json", encoding="utf-8"))
fin = max(e["camino"]["km_modelado"][1] or 0 for e in RES["escenarios"].values())
alt = [c for c in CR if c["km"] > fin]; cons = []
for c in alt:                                                # mismo cauce cortado varias veces seguidas: uno solo (el de mayor área)
    if cons and c["km"] - cons[-1]["km"] < 1.0 and abs(c["area_km2"] - cons[-1]["area_km2"]) / max(c["area_km2"], 1) < 0.6:
        if c["area_km2"] > cons[-1]["area_km2"]: cons[-1] = c
    else: cons.append(c)
guardar("cal_cruces.geojson", [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r5(v) for v in a84.transform(c["E"], c["N"])]},
                                "properties": dict(km=c["km"], area_km2=c["area_km2"], cota=c["z"], q=c["q"])} for c in cons])
RES["cruces_altos"] = dict(km_desde=round(fin, 1), n=len(cons), area_max_km2=max(c["area_km2"] for c in cons), q600_max=max(c["q"]["600"] for c in cons),
                           lista=[dict(km=c["km"], area_km2=c["area_km2"], cota=c["z"], q600=c["q"]["600"]) for c in cons])
print("cauces cruzados por encima del km %.1f: %d (área máx. %.1f km², %.2f m³/s con 600)" % (fin, len(cons), RES["cruces_altos"]["area_max_km2"], RES["cruces_altos"]["q600_max"]))
# ---------------------------------------------------------------- satélite: agua junto al río Calingasta (mismo criterio que mde_cal.py)
LP600 = ndi.binary_dilation(hmax(B + r"\IBER\q600_v5\post\hmax_15m.tif") > 0.05, iterations=3)
def agua_fecha(f):
    out = []
    for b in (2, 5, 6):
        a = np.full((NY, NX), np.nan, np.float32)
        with rasterio.open(f) as s: reproject(rasterio.band(s, b), a, dst_transform=T, dst_crs="EPSG:5344", src_nodata=0, dst_nodata=np.nan, resampling=Resampling.nearest)
        out.append(a)
    b3, b11, scl = out; mn = (b3 - b11) / np.maximum(b3 + b11, 1)
    ok = np.isfinite(scl) & ~np.isin(scl, [0, 3, 8, 9, 10, 11])
    # mismo criterio que SATELITE\s2_agua2.py: umbral del píxel mitad agua (por imagen) y brazos angostos por histéresis
    import sys as _s; _s.path.insert(0, SAT); _s._stdout_viejo = _s.stdout; from s2_agua2 import umbral_mezcla, umbral_fraccion   # s2_agua reenvuelve stdout: se guarda el anterior para que no cierre el buffer
    G_, S_ = np.nan_to_num(b3) * 1e-4, np.nan_to_num(b11) * 1e-4; zona = ok & (DIST <= 400)
    tm, _ = umbral_mezcla(G_, S_, mn, zona); t25 = umbral_fraccion(G_, S_, mn, zona, 0.25)
    nieve = (b3 > 2200) & (mn > 0.3)
    w0 = ok & (mn > tm) & ~nieve & (DIST <= 400)
    if t25 is not None:
        deb = ok & (mn > t25) & ~nieve & (DIST <= 400); lab, n = ndi.label(deb | w0, structure=np.ones((3, 3)))
        sem = np.zeros(n + 1, bool); sem[np.unique(lab[w0])] = True; sem[0] = False; w0 = w0 | (sem[lab] & deb)
    # sólo el fondo del valle (hasta 3 m sobre el lecho): arriba del km 25 el índice marca manchones en las laderas
    # (nieve residual, vegas, sombras) que no son agua del río
    w = w0 & (HAND <= 3); fuera = float((w0 & (HAND > 3)).sum()) * 1e-4
    # cerca de la junta el lecho de Los Patos entra en la franja: esa agua es de Los Patos (mancha del modelo de 600 m³/s), no del Calingasta
    w &= ~(LP600 & (DIST > 100))
    lab, n = ndi.label(w, structure=np.ones((3, 3)))
    if n:
        sz = ndi.sum(w, lab, range(1, n + 1)); keep = np.unique(lab[w & (DIST <= 80)]); keep = keep[keep > 0]; keep = keep[sz[keep - 1] >= 3]; w = np.isin(lab, keep)
    valido = ok & (DIST <= 80)
    return w, float(valido.sum() / max((DIST <= 80).sum(), 1)), fuera, ok
RES["satelite"] = {}
for f in sorted(glob.glob(SAT + r"\S2\s2_????????.tif")):
    fe = os.path.basename(f)[3:11]; w, val, fuera, okf = agua_fecha(f)
    RES["satelite"][fe] = dict(km2=round(float(w.sum()) * 1e-4, 3), visible=round(val, 2), fuera_valle_km2=round(fuera, 3))
    wc = CT.cerrar(w, px_m=abs(T.a))
    xs = [{"type": "Feature", "geometry": geo84(pg, 4), "properties": {"ha": round(pg.area / 1e4, 2)}} for pg in CT.poligonos(wc, T)]   # contorno continuo (contorno.py)
    # hilos: el río Calingasta corre todo el año; entre manchas a la vista el agua pasa por un brazo más angosto que el píxel.
    # Sólo se dibujan donde la imagen se ve (sin nubes en el 90 % del recorrido); bajo nubes no se infiere nada.
    if w.sum() >= 50:
        inv = ~T
        for ln in CT.hilos(wc, PK * 1000, DIST, HAND, T, pk_fin=float(PK[w].max()) * 1000, dmax=150):
            px = [inv * ln.interpolate(d).coords[0] for d in np.linspace(0, ln.length, max(int(ln.length / 10), 2))]
            vis = np.mean([okf[min(max(int(r), 0), okf.shape[0] - 1), min(max(int(c), 0), okf.shape[1] - 1)] for c, r in px])
            if vis >= 0.9: xs.append({"type": "Feature", "geometry": geo84(ln, 4), "properties": {"hilo": 1}})
    json.dump({"type": "FeatureCollection", "features": xs}, open(os.path.join(OUT, "cal_agua_sat_%s.geojson" % fe), "w", encoding="utf-8"), separators=(",", ":"))
    if fe in ("20261113", "20261208", "20261213", "20261215", "20261217"):
        RES["satelite"][fe]["dentro"] = {}
        for k, run in RUNS.items():
            Wm = ndi.binary_dilation(hmax(os.path.join(C, run, "post", "hmax_10m.tif")) > 0.05, iterations=3)       # tolerancia de 30 m
            RES["satelite"][fe]["dentro"][k] = round(float((w & Wm).sum() / max(w.sum(), 1)), 3)
    print("  satélite %s: %.2f km² junto al río Calingasta (%.0f %% del cauce visible; %.2f km² fuera del valle descartados)%s" % (fe, w.sum() * 1e-4, 100 * val, fuera,
          " · dentro del modelo: " + ", ".join("%s %.0f %%" % (k, 100 * v) for k, v in RES["satelite"][fe]["dentro"].items()) if "dentro" in RES["satelite"][fe] else ""))
# agua «más reciente» junto al río Calingasta: en cada lugar, la última imagen que lo ve (ver 2_datos_visor.py)
hecho = np.zeros((NY, NX), bool); xs = []; usa = {}; BANDA = DIST <= 80
KMC = np.clip((78.4 - PK) / 1.03, 0, None).astype(np.float32); BKM = (KMC // 10).astype(np.int16)     # km del camino a Los Azules (aprox., desde la villa)
cuenta = {}
for fe in ("20261220", "20261217", "20261215", "20261213", "20261208"):
    f = SAT + r"\S2\s2_%s.tif" % fe
    if not os.path.exists(f): continue
    w, val, fuera, okf = agua_fecha(f); toma = okf & ~hecho & BANDA
    if toma.sum() < 500: continue
    hecho |= okf & BANDA; wc = CT.cerrar(w & toma, px_m=abs(T.a))
    xs += [{"type": "Feature", "geometry": geo84(pg, 4), "properties": {"ha": round(pg.area / 1e4, 2), "fecha": fe}} for pg in CT.poligonos(wc, T)]
    for b in np.unique(BKM[BANDA]): cuenta.setdefault(int(b), {})[fe] = int((toma & (BKM == b)).sum())
for b, c in sorted(cuenta.items()):
    fe = max(c, key=c.get)
    if c[fe] > 0: usa.setdefault(fe, []).append(b * 10)
json.dump({"type": "FeatureCollection", "features": xs}, open(os.path.join(OUT, "cal_agua_sat_reciente.geojson"), "w", encoding="utf-8"), separators=(",", ":"))
RES["satelite_reciente"] = usa
print("  río Calingasta, más reciente (PK km por fecha):", usa)
# ---------------------------------------------------------------- HEC-RAS
fr = C + r"\HECRAS\post\_resumen.json"
if os.path.exists(fr):
    hr = json.load(open(fr, encoding="utf-8"))
    RES["hecras_600"] = dict(area_km2=round(hr["area_mojada_km2"], 2), iber_km2=round(hr["iber_area_km2"], 2), jaccard=round(hr["coincidencia_jaccard"], 3),
                             dh_mediana_m=round(hr["dif_prof_mediana_m"], 2), dh_p10_p90_m=[round(v, 2) for v in hr["dif_prof_p10_p90_m"]],
                             camino_km=hr["camino_km_agua"], camino_iber_km=hr["camino_iber_km_agua"], camino_coincidencia=round(hr["camino_coincidencia"], 3))
json.dump(RES, open(os.path.join(OUT, "cal_resumen.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("cal_resumen.json %.0f kB" % (os.path.getsize(os.path.join(OUT, "cal_resumen.json")) / 1024))
