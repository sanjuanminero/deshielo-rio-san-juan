# -*- coding: utf-8 -*-
"""Visor web · paso 2: datos vectoriales y resúmenes (GeoJSON en WGS84 y JSON) -> WEB\datos\
  - impacto por escenario (125/200/250/300/600 m³/s): calles y rutas con agua (OSM), camino a El Pachón, edificios con agua alrededor,
    cultivos con agua, por zona (Barreal, Tamberías–Los Pioneros, Calingasta);
  - agua detectada por Sentinel-2 en 15 fechas, exposición del 13/11, 8/12 y 15/12 (caminos, edificios, márgenes con vegetación);
  - sitios, noticias, traza del camino, comparación modelo–satélite por tramo (Rev. 1 y Rev. 2) y comprobación con diciembre."""
import sys as _sy, os as _os; _sy.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import contorno as CT
import os, sys, io, json, numpy as np, rasterio, fiona
from rasterio.warp import reproject, Resampling
from scipy import ndimage as ndi
from pyproj import Transformer
from shapely.geometry import shape, mapping, LineString
from shapely.ops import transform as stransform
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
B = r"E:\DAMS\RIO_LOS_PATOS"; M = B + r"\MDE"; SAT = B + r"\SATELITE"; OUT = B + r"\WEB\datos"
os.makedirs(OUT, exist_ok=True)
RUNS = {"125": "q125_v5", "200": "v5_n035", "250": "q250_v5", "300": "q300_v5", "600": "q600_v5"}   # 600: pico del 7/12 en La Plateada
FUS = B + r"\CONJUNTO\fusion"
a84 = Transformer.from_crs(5344, 4326, always_xy=True); de84 = Transformer.from_crs(4326, 5344, always_xy=True)
r5 = lambda v: round(float(v), 5)

def guardar(nombre, feats):
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(OUT, nombre), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print("  %-34s %5d elementos · %6.0f kB" % (nombre, len(feats), os.path.getsize(os.path.join(OUT, nombre)) / 1024))

def geo84(g, tol=0.0):
    g = stransform(lambda x, y, z=None: a84.transform(x, y), g if not tol else g.simplify(tol, preserve_topology=True))
    def rnd(c):
        return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [r5(c[0]), r5(c[1])]
    m = mapping(g); return {"type": m["type"], "coordinates": rnd(m["coordinates"])}

# ---------------------------------------------------------------- grilla del modelo (15 m)
with rasterio.open(M + r"\cobertura_15m.tif") as s: COB = s.read(1); PROF = s.profile; T = s.transform
RAMA = np.load(M + r"\rama_celda.npy"); PK = np.load(M + r"\pk_celda.npy") / 1000
NY, NX = COB.shape
ZONAS = {"barreal": ("Barreal", 33.0, 50.0), "tamberias": ("Tamberías y Los Pioneros", 56.0, 68.0), "calingasta": ("Calingasta", 68.0, 90.0)}
def zona_de(i, j):
    if not (0 <= i < NY and 0 <= j < NX) or RAMA[i, j] != 2: return None
    for z, (_, a, b) in ZONAS.items():
        if a <= PK[i, j] < b: return z
    return None
ij = lambda E, N: (int((T.f - N) / 15), int((E - T.c) / 15))

def hmax(run):
    h = np.zeros(COB.shape, np.float32)
    fu = os.path.join(FUS, {v: k for k, v in RUNS.items()}[run], "hmax_15m.tif")      # modelo conjunto con el río Calingasta aguas abajo del km 73
    with rasterio.open(fu if os.path.exists(fu) else os.path.join(B, "IBER", run, "post", "hmax_15m.tif")) as s:
        reproject(rasterio.band(s, 1), h, dst_transform=T, dst_crs=PROF["crs"], src_nodata=s.nodata, dst_nodata=0, resampling=Resampling.nearest)
    return np.nan_to_num(h)

# ---------------------------------------------------------------- vías y edificios (OpenStreetMap)
osm = json.load(open(SAT + r"\EXPO\osm_expo.json", encoding="utf-8"))["elements"]
VIAS, EDIF = [], []
NOMBRE_CLASE = {"primary": "ruta", "secondary": "ruta", "tertiary": "calle/camino", "unclassified": "calle/camino", "residential": "calle",
                "track": "huella", "service": "acceso", "living_street": "calle"}
for e in osm:
    t = e.get("tags", {})
    if "highway" in t and t["highway"] not in ("footway", "path", "cycleway", "steps"):
        xy = np.array([de84.transform(g["lon"], g["lat"]) for g in e["geometry"]])
        if len(xy) > 1: VIAS.append((t.get("name") or t.get("ref") or "", NOMBRE_CLASE.get(t["highway"], t["highway"]), xy))
    elif "building" in t:
        xy = np.array([de84.transform(g["lon"], g["lat"]) for g in e["geometry"]]); EDIF.append(xy.mean(0))
ORIG = [""] * len(EDIF)
# barrio Balcón de Ansilta (Barreal): sus viviendas no están en OpenStreetMap; techos detectados sobre la imagen de alta resolución
for f in json.load(open(SAT + r"\EXPO\barrio_ansilta.geojson", encoding="utf-8"))["features"]:
    if f["geometry"]["type"] == "Point": EDIF.append(np.array(de84.transform(*f["geometry"]["coordinates"]))); ORIG.append("Balcón de Ansilta")
EDIF = np.array(EDIF)
CAMINO = [(f["properties"], np.array(f["geometry"]["coordinates"])[:, :2]) for f in json.load(open(B + r"\CAMINO\camino.geojson", encoding="utf-8"))["features"]]
# Progresivas del camino a El Pachón en el visor: km 0 en el inicio del camino (Villa Pituil), como el camino a Los Azules (km 0
# en la villa). La traza del proyecto tiene el km 0 en la junta Blanco – Los Patos y empieza en el km −34,06; acá se suma KM0.
KM0 = 34.06
for p_, _ in CAMINO: p_["km_ini"] = round(p_["km_ini"] + KM0, 2); p_["km_fin"] = round(p_["km_fin"] + KM0, 2)
import re as _re
kmP = lambda via: _re.sub(r"(Camino a El Pachón km )(-?[\d.]+)", lambda m: m.group(1) + ("%.1f" % (float(m.group(2)) + KM0)), via)
print("vías OSM %d · edificios OSM %d · camino a El Pachón %d tramos" % (len(VIAS), len(EDIF), len(CAMINO)))

def muestreo(xy, paso=5.0):
    seg = np.hypot(*np.diff(xy, axis=0).T); L = np.r_[0, np.cumsum(seg)]; s = np.arange(0, L[-1] + 1e-6, paso)
    return np.column_stack([np.interp(s, L, xy[:, 0]), np.interp(s, L, xy[:, 1])]), s

def h_en(H, pts):
    ii = ((T.f - pts[:, 1]) / 15).astype(int); jj = ((pts[:, 0] - T.c) / 15).astype(int)
    v = (ii >= 0) & (jj >= 0) & (ii < NY) & (jj < NX); h = np.zeros(len(pts), np.float32); h[v] = H[ii[v], jj[v]]; return h, ii, jj

def corridas(m, hueco=4):
    """tramos mojados; se unen los huecos de hasta 20 m"""
    if not m.any(): return []
    m = m.copy(); idx = np.flatnonzero(m)
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= hueco + 1: m[a:b] = True
    d = np.diff(np.r_[0, m.astype(int), 0]); return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))

clase_h = lambda h: 1 if h < 0.3 else (2 if h < 1.0 else 3)

# ---------------------------------------------------------------- impacto por escenario
RES = {"escenarios": {}, "zonas": {z: {"nombre": n, "pk": [a, b]} for z, (n, a, b) in ZONAS.items()}, "camino": {}}
INF = json.load(open(B + r"\INFORME\resultados_lpa.json", encoding="utf-8"))
COBJ = json.load(open(B + r"\INFORME\coberturas_mojadas.json", encoding="utf-8"))
INV = json.load(open(B + r"\CAMINO\invasiones.json", encoding="utf-8"))
for q, run in RUNS.items():
    print("== %s m³/s (%s)" % (q, run))
    H = hmax(run); W = H > 0.05
    ri = json.load(open(os.path.join(B, "IBER", run, "post", "_resumen.json"), encoding="utf-8"))
    fj = os.path.join(FUS, q, "_resumen.json")
    if os.path.exists(fj): fz = json.load(open(fj, encoding="utf-8")); ri["hitos"].update(fz["hitos"]); ri["peligro_km2"] = fz["peligro_km2"]; ri["q_out_final"] = fz["conjunto"]["q_out"]
    RES["escenarios"][q] = dict(corrida=run, area_km2=round(float(W.sum()) * 225e-6, 2), area_30_km2=round(float((H > 0.3).sum()) * 225e-6, 2),
                               peligro_km2={k: round(v, 2) for k, v in ri["peligro_km2"].items()}, q_salida=round(ri["q_out_final"], 1),
                               cultivos_ha=COBJ[q]["cultivos"] if q in COBJ else round(float((W & (COB == 40)).sum()) * 0.0225, 1),
                               construido_ha=COBJ[q]["construido"] if q in COBJ else round(float((W & (COB == 50)).sum()) * 0.0225, 1),
                               observaciones=[dict(id=o["id"], nombre=o["nombre"], agua_a_m=round(o["dist_min_agua_m"]), h_cerca_m=round(o["h_max_cerca_m"], 2),
                                                   cumple=o["cumple"]) for o in ri["observaciones"]],
                               hitos={k: dict(h=round(v["h_p90"], 2), v=round(v["v_p90"], 2), peligro=int(v["peligro_max"]), agua_a_m=round(v["dist_agua_m"]))
                                      for k, v in ri["hitos"].items()})
    # vías OSM por zona
    feats, porz = [], {z: dict(calles_m=0.0, calles_30_m=0.0, vias={}) for z in ZONAS}
    for nom, cl, xy in VIAS:
        pts, s = muestreo(xy); h, ii, jj = h_en(H, pts); m = h > 0.05
        for a, b in corridas(m):
            L = (b - a) * 5.0
            if L < 15: continue
            c = (a + b) // 2; z = zona_de(ii[c], jj[c]); hm = float(h[a:b].max()); mojado = float(m[a:b].sum() * 5)
            if z:
                porz[z]["calles_m"] += mojado; porz[z]["calles_30_m"] += float((h[a:b] > 0.3).sum() * 5)
                k = nom or "(sin nombre: %s)" % cl; porz[z]["vias"][k] = porz[z]["vias"].get(k, 0) + mojado
            feats.append({"type": "Feature", "geometry": geo84(LineString(pts[a:b + 1] if b + 1 <= len(pts) else pts[a:b])),
                          "properties": dict(via=nom or cl, clase=cl, zona=z or "", largo_m=round(L), h_max=round(hm, 2), cls=clase_h(hm))})
    # camino a El Pachón: mismo muestreo
    cam_m, cam30 = 0.0, 0.0
    for p, xy in CAMINO:
        pts, s = muestreo(xy); h, ii, jj = h_en(H, pts); m = h > 0.05
        for a, b in corridas(m, hueco=11):                               # igual que las láminas: huecos < 60 m unidos
            L = (b - a) * 5.0
            if L < 15: continue
            hm = float(h[a:b].max()); km = p["km_ini"] + (p["km_fin"] - p["km_ini"]) * s[(a + b) // 2] / max(s[-1], 1)
            cam_m += L; cam30 += float((h[a:b] > 0.3).sum() * 5)
            feats.append({"type": "Feature", "geometry": geo84(LineString(pts[a:min(b + 1, len(pts))])),
                          "properties": dict(via="Camino a El Pachón km %.1f" % km, clase="camino a El Pachón", zona="camino", largo_m=round(L), h_max=round(hm, 2), cls=clase_h(hm))})
    guardar("caminos_%s.geojson" % q, feats)
    inv = INV["invasiones"].get(q)
    RES["camino"][q] = dict(km_agua=round((sum(x["largo_m"] for x in inv) if inv else cam_m) / 1000, 1),
                            km_30=round((sum(x["largo_h_mayor_30cm_m"] for x in inv) if inv else cam30) / 1000, 1),
                            tramos=[dict(km_ini=round(x["km_ini"] + KM0, 2), km_fin=round(x["km_fin"] + KM0, 2), h_max=x["h_max"], peligro=x["clase_max"]) for x in inv if x["largo_m"] >= 100] if inv else [],
                            fuente="láminas LPA02 (CAMINO/invasiones.json)" if inv else "muestreo del visor cada 5 m")
    # edificios: distancia al agua
    D = ndi.distance_transform_edt(~W) * 15
    Hd = ndi.maximum_filter(H, size=7)                                    # agua más profunda a ±45 m
    ef = []
    for (E, N), org in zip(EDIF, ORIG):
        i, j = ij(E, N)
        if not (0 <= i < NY and 0 <= j < NX) or D[i, j] > 50: continue
        z = zona_de(i, j)
        ef.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r5(v) for v in a84.transform(E, N)]},
                   "properties": dict(zona=z or "", agua_a_m=round(float(D[i, j])), h_cerca=round(float(Hd[i, j]), 2), barrio=org)})
        if z:
            porz[z]["edificios_50m"] = porz[z].get("edificios_50m", 0) + 1
            if D[i, j] == 0: porz[z]["edificios_mojados"] = porz[z].get("edificios_mojados", 0) + 1
            if org: porz[z]["ansilta_50m"] = porz[z].get("ansilta_50m", 0) + 1
            if org and D[i, j] == 0: porz[z]["ansilta_mojados"] = porz[z].get("ansilta_mojados", 0) + 1
    guardar("edificios_%s.geojson" % q, [f for f in ef if f["properties"]["agua_a_m"] == 0])
    for z, (_, a, b) in ZONAS.items():
        mz = (RAMA == 2) & (PK >= a) & (PK < b)
        RES["zonas"][z][q] = dict(calles_km=round(porz[z]["calles_m"] / 1000, 2), calles_30_km=round(porz[z]["calles_30_m"] / 1000, 2),
                                  vias=sorted([[k, round(v)] for k, v in porz[z]["vias"].items() if v >= 30], key=lambda x: -x[1])[:12],
                                  edificios_50m=porz[z].get("edificios_50m", 0), edificios_mojados=porz[z].get("edificios_mojados", 0), ansilta_50m=porz[z].get("ansilta_50m", 0), ansilta_mojados=porz[z].get("ansilta_mojados", 0),
                                  cultivos_ha=round(float((W & mz & (COB == 40)).sum()) * 0.0225, 1),
                                  agua_km2=round(float((W & mz).sum()) * 225e-6, 2), agua_30_km2=round(float(((H > 0.3) & mz).sum()) * 225e-6, 2))
        print("  %-26s calles %.2f km (%.2f > 30 cm) · edificios < 50 m %d (mojados %d) · cultivos %.1f ha" % (
            ZONAS[z][0], *[RES["zonas"][z][q][k] for k in ("calles_km", "calles_30_km", "edificios_50m", "edificios_mojados", "cultivos_ha")]))
    print("  camino a El Pachón %.1f km con agua (%.1f > 30 cm)" % (RES["camino"][q]["km_agua"], RES["camino"][q]["km_30"]))
RES["llegada_200_h"] = {k: round(v) for k, v in INF["llegada_200_h"].items()}
hr = json.load(open(B + r"\HECRAS\post\_resumen.json", encoding="utf-8"))
RES["hecras_200"] = dict(area_km2=round(hr["area_mojada_km2"], 1), iber_km2=round(hr["iber_area_km2"], 1), jaccard=round(hr["coincidencia_jaccard"], 3),
                         solo_iber_km2=round(hr["solo_iber_km2"], 1), solo_hecras_km2=round(hr["solo_hecras_km2"], 1),
                         dh_mediana_m=round(hr["dif_prof_mediana_m"], 2), dh_p10_p90_m=[round(v, 2) for v in hr["dif_prof_p10_p90_m"]],
                         hitos={k: dict(h=round(v["h_p90"], 2), iber=round(v["iber_h_p90"], 2)) for k, v in hr["hitos"].items()})
f6 = B + r"\HECRAS_600\post\_resumen.json"
if os.path.exists(f6):
    h6 = json.load(open(f6, encoding="utf-8"))
    RES["hecras_600"] = dict(area_km2=round(h6["area_mojada_km2"], 1), iber_km2=round(h6["iber_area_km2"], 1), jaccard=round(h6["coincidencia_jaccard"], 3),
                             solo_iber_km2=round(h6["solo_iber_km2"], 1), solo_hecras_km2=round(h6["solo_hecras_km2"], 1),
                             dh_mediana_m=round(h6["dif_prof_mediana_m"], 2), dh_p10_p90_m=[round(v, 2) for v in h6["dif_prof_p10_p90_m"]])
# encuadre de cada zona (celdas mojadas con 300 m³/s + 600 m)
H3 = hmax(RUNS["300"]) > 0.05
for z, (_, a, b) in ZONAS.items():
    ii, jj = np.nonzero(H3 & (RAMA == 2) & (PK >= a) & (PK < b))
    x0, x1 = T.c + jj.min() * 15 - 600, T.c + jj.max() * 15 + 600; y0, y1 = T.f - ii.max() * 15 - 600, T.f - ii.min() * 15 + 600
    (lo0, la0), (lo1, la1) = a84.transform(x0, y0), a84.transform(x1, y1); RES["zonas"][z]["bbox"] = [r5(la0), r5(lo0), r5(la1), r5(lo1)]
xs = np.concatenate([xy[:, 0] for p, xy in CAMINO if p["km_fin"] > KM0 - 1]); ys = np.concatenate([xy[:, 1] for p, xy in CAMINO if p["km_fin"] > KM0 - 1])
(lo0, la0), (lo1, la1) = a84.transform(xs.min(), ys.min()), a84.transform(xs.max(), ys.max()); RES["camino"]["bbox"] = [r5(la0), r5(lo0), r5(la1), r5(lo1)]

# ---------------------------------------------------------------- camino a El Pachón: traza y mojones cada 5 km
f_tr, f_km = [], []
for p, xy in CAMINO:
    f_tr.append({"type": "Feature", "geometry": geo84(LineString(xy), 3), "properties": dict(tramo=p["tramo"], km_ini=p["km_ini"], km_fin=p["km_fin"])})
    pts, s = muestreo(xy, 10.0); km = p["km_ini"] + (p["km_fin"] - p["km_ini"]) * s / max(s[-1], 1)
    for k in np.arange(np.ceil(p["km_ini"] / 5) * 5, p["km_fin"], 5):
        i = int(np.argmin(abs(km - k))); f_km.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r5(v) for v in a84.transform(*pts[i])]}, "properties": {"km": int(k)}})
guardar("camino_traza.geojson", f_tr); guardar("camino_km.geojson", f_km)

# ---------------------------------------------------------------- sitios y noticias
HI = json.load(open(M + r"\hitos.json", encoding="utf-8"))
guardar("sitios.geojson", [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r5(h["lon"]), r5(h["lat"])]},
                            "properties": dict(nombre=k, pk=round(h["pk"] / 1000, 1), rio=h["tramo"])} for k, h in HI.items()] +
        [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-69.1772, -31.2525]}, "properties": dict(nombre="Aforo San Juan en Km 101 (11211)", pk=None, rio="san_juan")}])   # SNIH; fuera del modelo
nf = []
for l in ("noticias_puntos", "noticias_lineas"):
    with fiona.open(B + r"\ENTREGA\QGIS\datos\LosPatos_vectores.gpkg", layer=l) as f:
        for x in f: nf.append({"type": "Feature", "geometry": geo84(shape(x["geometry"])), "properties": dict(x["properties"])})
guardar("noticias.geojson", nf)

# ---------------------------------------------------------------- satélite
SER = json.load(open(SAT + r"\serie.json", encoding="utf-8"))
# agua de cada fecha: polígonos desde las máscaras S2\agua_AAAAMMDD.tif (mismo criterio que sat_exportar.py: simplificado 5 m, sin manchas < 300 m²)
from rasterio import features
import glob
for f in sorted(glob.glob(SAT + r"\S2\agua_????????.tif")):
    fe = os.path.basename(f)[5:13]
    with rasterio.open(f) as src: a = src.read(1); Ta = src.transform
    # contorno continuo (contorno.py, 21/12): cierre de 20 m, islas de menos de 0,5 ha rellenas, bordes suavizados
    xs = [{"type": "Feature", "geometry": geo84(pg, 4), "properties": {"ha": round(pg.area / 1e4, 2)}} for pg in CT.poligonos(CT.cerrar(a == 1, px_m=abs(Ta.a)), Ta)]
    guardar("agua_sat_%s.geojson" % fe, xs)
# agua «más reciente»: en cada lugar, la última imagen que lo ve sin nubes, nieve ni sombra (las dos órbitas de Sentinel-2
# cubren partes distintas: la de las 11:41 no llega a Sombreros ni al oeste; la de las 11:51 sí)
RECIENTE = [f for f in ("20261220", "20261217", "20261215", "20261213", "20261208") if os.path.exists(SAT + r"\S2\agua_%s.tif" % f)]
sys.path.insert(0, SAT); from tramos import TRAMOS
TR = np.load(SAT + r"\tramo10.npy"); VA = np.load(SAT + r"\valle10.npy")
hecho = None; xs = []; usa = {}
for fe in RECIENTE:
    with rasterio.open(SAT + r"\S2\agua_%s.tif" % fe) as src: a = src.read(1); Ta = src.transform
    if hecho is None: hecho = np.zeros(a.shape, bool)
    toma = (a != 255) & VA & ~hecho
    if toma.sum() < 1000: continue
    hecho |= (a != 255) & VA
    xs += [{"type": "Feature", "geometry": geo84(pg, 4), "properties": {"ha": round(pg.area / 1e4, 2), "fecha": fe}} for pg in CT.poligonos(CT.cerrar((a == 1) & toma, px_m=abs(Ta.a)), Ta)]
    for k in range(len(TRAMOS)):
        m = (TR == k) & VA; n = int((toma & m).sum())
        if n > 0.3 * m.sum(): usa.setdefault(TRAMOS[k][0], fe)
    del a, toma
guardar("agua_sat_reciente.geojson", xs)
RECI = dict(fechas=RECIENTE, por_tramo=usa)
print("  más reciente por tramo:", usa)
# qué tocaba el agua en cada fecha con exposición calculada (expo.py: antes = 2/5/2026, vegetación = 13/11/2025)
FEXPO = ("20261113", "20261208", "20261213", "20261215", "20261217")
pt84 = lambda r: {"type": "Point", "coordinates": [r5(v) for v in a84.transform(r["E"], r["N"])]}
expo = {}
for fe in FEXPO:
    X = json.load(open(SAT + r"\EXPO\expo_20260502_%s.json" % fe, encoding="utf-8"))
    for c_ in X["caminos"]: c_["via"] = kmP(c_["via"])
    guardar("sat_caminos_%s.geojson" % fe, [{"type": "Feature", "geometry": pt84(r), "properties": dict(via=r["via"], clase=r["clase"], largo_m=round(r["largo_m"]),
             con_agua_m=round(r["con_agua_m"]), ya_antes="sí" if r["ya_antes"] else "no", tramo=r["tramo"])} for r in X["caminos"]])
    guardar("sat_focos_%s.geojson" % fe, [{"type": "Feature", "geometry": pt84(r), "properties": dict(ha=round(r["ha"], 2), tramo=r["tramo"], cerca_de=r["cerca_de"],
             dist_km=round(r["dist_km"], 2))} for r in X["focos"]])
    pa = [c for c in X["caminos"] if c["via"].startswith("Camino a El Pachón") and c["con_agua_m"] >= 100]
    expo[fe] = dict(vias_agua=sum(1 for c in X["caminos"] if c["con_agua_m"] > 0), pachon_tramos=len(pa), pachon_km=round(sum(c["con_agua_m"] for c in pa) / 1000, 1),
                    edificios=len(X["edificios"]), focos_ha=round(sum(x["ha"] for x in X["focos"]), 0), pueblos=X["pueblos"],
                    vias=[[c["via"], round(c["con_agua_m"])] for c in sorted(X["caminos"], key=lambda c: -c["con_agua_m"]) if not c["via"].startswith("Camino a El Pachón") and c["con_agua_m"] >= 50][:8])
EXP = json.load(open(SAT + r"\EXPO\expo_20260502_20261113.json", encoding="utf-8"))
for c_ in EXP["caminos"]: c_["via"] = kmP(c_["via"])
OBS = json.load(open(SAT + r"\EXPO\observaciones_satelite.json", encoding="utf-8"))
RES["satelite"] = dict(serie={fe: {t["tramo"]: [round(t["km2"], 3), round(t["valido"], 3)] for t in v} for fe, v in SER.items()},
                       observaciones=OBS, pueblos=EXP["pueblos"], tramos_antes_despues=EXP["tramos"], expo=expo,
                       caminos_1311=[dict(via=c["via"], clase=c["clase"], con_agua_m=round(c["con_agua_m"]), largo_m=round(c["largo_m"]), nuevo=not c["ya_antes"], tramo=c["tramo"]) for c in EXP["caminos"]],
                       edificios_1311=len(EXP["edificios"]), focos_ha=round(sum(f["ha"] for f in EXP["focos"]), 1), reciente=RECI)
CMP = json.load(open(SAT + r"\comparacion_20261113.json", encoding="utf-8"))
RES["calibracion"] = dict(fecha=CMP["fecha"], tolerancia_m=CMP["tolerancia_m"],
                          corridas={k: CMP["corridas"][k] for k in ("v4_n035", "v5_n035", "q125_v5", "q250_v5", "q300_v5", "q600_v5")})
# comprobación con diciembre: mismas corridas (revisión 2) contra el agua del 8/12 (día siguiente al pico) y del 15/12
RES["calibracion"]["comprobacion"] = {fe: {k: c["corridas"][k] for k in ("q125_v5", "v5_n035", "q250_v5", "q300_v5", "q600_v5")} for fe in ("20261113", "20261208", "20261213", "20261215", "20261217")
                                      for c in [json.load(open(SAT + r"\comparacion_%s.json" % fe, encoding="utf-8"))]}
json.dump(RES, open(os.path.join(OUT, "resumen.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("resumen.json %.0f kB" % (os.path.getsize(os.path.join(OUT, "resumen.json")) / 1024))
