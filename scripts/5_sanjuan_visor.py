# -*- coding: utf-8 -*-
r"""Visor web · río San Juan (Ignacio de la Roza → Encón): capas y datos de la página sanjuan.html.
   python 5_sanjuan_visor.py sat            -> WEB_BUILD\sj_s2_<fecha>.tif (Sentinel-2 en falso color, agua en azul oscuro) y datos\sj_agua_<fecha>.geojson
   python 5_sanjuan_visor.py capas q ...    -> WEB_BUILD\sj_prof_<q>.tif, sj_peli_<q>.tif (q: carpeta de IBER_EXT con post\)
   python 5_sanjuan_visor.py datos          -> datos\sj_resumen.json, sj_vias_<q>.geojson, sj_edificios_<q>.geojson, sj_eje.geojson, sj_hitos.geojson
Después: 3b_teselas_capa.bat 9-14 near sj_prof_... (y bilinear para sj_s2_...)."""
import os, sys, io, json, glob, importlib.util, numpy as np, rasterio
from rasterio import features
from rasterio.warp import Resampling
from scipy import ndimage as ndi
from shapely.geometry import shape, mapping
from shapely.ops import unary_union, transform as sh_transform
from pyproj import Transformer
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
# funciones de color de 1_rasters_color.py (sólo la parte de arriba: el final corre todas sus capas)
import types
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "1_rasters_color.py"), encoding="utf-8").read().split("\nCAPAS = {}")[0]
RC = types.ModuleType("rc"); exec(compile(_src.replace("sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding=\"utf-8\")", ""), "1_rasters_color.py", "exec"), RC.__dict__)
SJ = r"E:\DAMS\RIO_SAN_JUAN"; M = SJ + r"\MODELO"; IB = SJ + r"\IBER_EXT"; OUT = RC.OUT; DAT = r"E:\DAMS\RIO_LOS_PATOS\WEB\datos"
GR = json.load(open(os.path.join(M, "grilla.json")))
a_ll = Transformer.from_crs(5344, 4326, always_xy=True).transform
FECHAS = ["20261105", "20261127", "20261205", "20261215", "20261217"]

def gj_ll(geom, props=None, simp=None):
    g = geom.simplify(simp) if simp else geom
    return {"type": "Feature", "properties": props or {}, "geometry": mapping(sh_transform(lambda x, y, z=None: a_ll(x, y), g))}
def guardar(nom, feats):
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(DAT, nom), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("  %-34s %5d elementos · %5.0f kB" % (nom, len(feats), os.path.getsize(os.path.join(DAT, nom)) / 1024))

def valle10(sh):
    d = ndi.binary_dilation(np.load(os.path.join(M, "dominio.npy")), iterations=40)        # dominio + 600 m
    ii = np.minimum(((np.arange(sh[0]) + 0.5) * 10 / GR["res"]).astype(int), d.shape[0] - 1); jj = np.minimum(((np.arange(sh[1]) + 0.5) * 10 / GR["res"]).astype(int), d.shape[1] - 1)
    return d[ii][:, jj]

def sat():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(SJ, "SAT"))
    global CT, PK10, D10, HAND10, CS_FR
    import contorno as CT
    with rasterio.open(os.path.join(SJ, "SAT", "S2", "agua_20261215.tif")) as s_: sh10 = s_.shape   # grilla de 10 m del satélite (sin importar s2_sj: reenvuelve stdout)
    def a10(a):
        ii = np.minimum(((np.arange(sh10[0]) + 0.5) * 10 / GR["res"]).astype(int), a.shape[0] - 1); jj = np.minimum(((np.arange(sh10[1]) + 0.5) * 10 / GR["res"]).astype(int), a.shape[1] - 1)
        return a[ii][:, jj]
    PK10 = a10(np.load(os.path.join(M, "pk_celda.npy"), mmap_mode="r")); D10 = a10(np.load(os.path.join(M, "dist_eje.npy"), mmap_mode="r"))
    HAND10 = np.load(os.path.join(SJ, "SAT", "hand_lecho10.npy"))
    CS_FR = {k: v["frente_sat_km"] for k, v in json.load(open(os.path.join(IB, "cal_sat.json"), encoding="utf-8"))["fechas"].items()}
    for f in FECHAS:
        src = os.path.join(SJ, "SAT", "S2", "s2_%s.tif" % f)
        with rasterio.open(src) as s: A = s.read(); prof = s.profile
        V = valle10(A.shape[1:])
        # falso color B11 / B08 / B03: el agua sale azul oscuro / negra, la vegetación verde, el suelo desnudo rosado
        rgb = np.zeros((3,) + A.shape[1:], np.uint8)
        for k, (b, lo, hi) in enumerate([(2, 300, 4200), (1, 300, 4200), (0, 200, 2600)]):
            rgb[k] = np.clip((A[b].astype(np.float32) - lo) / (hi - lo) * 255, 0, 255)
        rgb[:, ~V | (A[0] == 0)] = 0
        tmp = os.path.join(OUT, "_sj_%s.tif" % f)
        with rasterio.open(tmp, "w", **dict(prof, count=3, dtype="uint8", nodata=0, predictor=1)) as d: d.write(rgb)
        RC.a_mercator(tmp, lambda a: np.concatenate([a.astype(np.uint8), np.where(a.max(0) > 0, 255, 0).astype(np.uint8)[None]]), "sj_s2_%s" % f, rs=Resampling.bilinear)
        os.remove(tmp)
        with rasterio.open(os.path.join(SJ, "SAT", "S2", "agua_%s.tif" % f)) as s: W = (s.read(1) == 1); T = s.transform
        # contorno continuo (contorno.py): cierre de 20 m e islas chicas rellenas; los huecos aguas arriba del frente, como hilo punteado
        W = CT.cerrar(W & V)
        pol = CT.poligonos(W, T)
        fr = CS_FR.get(f)
        hl = CT.hilos(W, PK10, D10, HAND10, T, pk_fin=fr * 1000) if fr else []
        guardar("sj_agua_%s.geojson" % f, ([gj_ll(unary_union(pol).buffer(0), {"fecha": f}, 4)] if pol else []) + [gj_ll(l, {"fecha": f, "hilo": 1}, 4) for l in hl])
        print("   %s: %d manchas, %d hilos punteados" % (f, len(pol), len(hl)))

def capas(corridas):
    for c in corridas:
        if c == "hecras":
            RC.a_mercator(os.path.join(SJ, "HECRAS_EXT", "post", "hmax_15m.tif"), lambda a: RC.rampa(np.where(a[0] < -1, 0, a[0])), "sj_prof_hecras", dst_nodata=-9999.0); continue
        P = os.path.join(IB, c, "post"); q = c.split("_")[0]
        RC.a_mercator(os.path.join(P, "hmax_20m.tif"), lambda a: RC.rampa(np.where(a[0] < -1, 0, a[0])), "sj_prof_%s" % q, dst_nodata=-9999.0)
        RC.a_mercator(os.path.join(P, "peligro_20m.tif"), lambda a: RC.paleta(a[0], {k + 1: col for k, col in enumerate(RC.PELI)}), "sj_peli_%s" % q)

def fondo(f="20261215"):
    # Sentinel-2 en color natural, todo el recuadro del modelo: fondo fijo del visor
    # sólo el valle (dominio + 1,5 km): la imagen entera pesa 250 MB en teselas
    src = os.path.join(SJ, "SAT", "S2", "color_%s.tif" % f)
    with rasterio.open(src) as s_: A = s_.read(); prof = s_.profile
    d = ndi.binary_dilation(np.load(os.path.join(M, "dominio.npy")), iterations=100)
    ii = np.minimum(((np.arange(A.shape[1]) + 0.5) * 10 / GR["res"]).astype(int), d.shape[0] - 1); jj = np.minimum(((np.arange(A.shape[2]) + 0.5) * 10 / GR["res"]).astype(int), d.shape[1] - 1)
    A[:, ~d[ii][:, jj]] = 0
    tmp = os.path.join(OUT, "_color_%s.tif" % f)
    with rasterio.open(tmp, "w", **prof) as o: o.write(A)
    RC.a_mercator(tmp, lambda a: np.concatenate([a.astype(np.uint8), np.where(a.max(0) > 0, 255, 0).astype(np.uint8)[None]]), "sj_color_%s" % f, rs=Resampling.bilinear)
    os.remove(tmp)

def capa_cal():
    P = os.path.join(IB, "calv3_fi70", "post_756h")   # 17/12, día de la última imagen
    RC.a_mercator(os.path.join(P, "hmax_20m.tif"), lambda a: RC.rampa(np.where(a[0] < -1, 0, a[0])), "sj_cal_prof", dst_nodata=-9999.0)

if __name__ == "__main__":
    if sys.argv[1] == "sat": sat()
    elif sys.argv[1] == "capas": capas(sys.argv[2:])
    elif sys.argv[1] == "cal": capa_cal()
    elif sys.argv[1] == "fondo": fondo()
    elif sys.argv[1] == "datos": exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "5b_sanjuan_datos.py"), encoding="utf-8").read())
