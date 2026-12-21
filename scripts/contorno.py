# -*- coding: utf-8 -*-
r"""Contorno continuo del agua observada para el visor (21/12/2026).
La máscara de agua de Sentinel-2 (10 m) sale cortada: los brazos angostos y las islas con vegetación dejan huecos de uno o
dos píxeles entre manchas que son el mismo río. Para dibujar el contorno: cierre morfológico de radio R píxeles (sólo une
manchas a menos de 2R píxeles), islas de menos de HUECO_HA rellenas, manchas de menos de MIN_M2 descartadas, y bordes suavizados.
La superficie de agua de las tablas sigue saliendo de la máscara sin cerrar."""
import numpy as np
from scipy import ndimage as ndi
from rasterio import features
from shapely.geometry import shape

def disco(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]; return x * x + y * y <= r * r + r

def cerrar(w, r=2, hueco_ha=0.5, px_m=10.0, permitido=None):
    c = ndi.binary_closing(np.pad(w, r + 1), structure=disco(r))[r + 1:-(r + 1), r + 1:-(r + 1)] | w
    if permitido is not None: c &= (permitido | w)
    h = ndi.binary_fill_holes(c) & ~c
    lab, n = ndi.label(h)
    if n:
        sz = ndi.sum(h, lab, range(1, n + 1)) * px_m * px_m / 1e4; chico = np.zeros(n + 1, bool); chico[1:] = sz < hueco_ha; c |= chico[lab]
    return c

def poligonos(w, transform, min_m2=300, simp=5.0, suave=6.0):
    m = w.astype(np.uint8); out = []
    for g, v in features.shapes(m, mask=m == 1, transform=transform, connectivity=8):
        pg = shape(g)
        if pg.area < min_m2: continue
        pg = pg.buffer(suave, join_style=1).buffer(-suave, join_style=1).simplify(simp)
        if not pg.is_empty and pg.area >= min_m2: out.append(pg)
    return out

def hilos(w, PK, D, HAND, transform, pk_fin, pk_ini=None, dmax=300, px_m=10.0):
    """Tramos sin agua visible entre manchas, aguas arriba del frente: el agua tiene que pasar por ahí, pero por un hilo más angosto
    que un píxel. Se dibujan como línea punteada por el camino más bajo (costo = altura sobre el lecho) entre la mancha de
    arriba y la de abajo. Devuelve una lista de LineString en coordenadas de la grilla."""
    from skimage.graph import route_through_array
    from shapely.geometry import LineString
    lab, n = ndi.label(w, structure=np.ones((3, 3)))
    if not n: return []
    idx = np.arange(1, n + 1)
    pmin = ndi.minimum(PK, lab, idx); pmax = ndi.maximum(PK, lab, idx); sz = ndi.sum(w, lab, idx)
    ok = (sz >= 5) & (pmin < pk_fin) & ((pmin >= pk_ini) if pk_ini is not None else True)
    orden = idx[ok][np.argsort(pmin[ok])]
    out = []; alcanzado = None
    for k in orden:
        if alcanzado is None: alcanzado = pmax[k - 1]; ult = k; continue
        if pmin[k - 1] > alcanzado + 100:                       # hueco de más de 100 m de progresiva
            a = np.argwhere(lab == ult); b = np.argwhere(lab == k)
            pa = a[np.argmax(PK[a[:, 0], a[:, 1]])]; pb = b[np.argmin(PK[b[:, 0], b[:, 1]])]
            i0, i1 = min(pa[0], pb[0]) - 40, max(pa[0], pb[0]) + 41; j0, j1 = min(pa[1], pb[1]) - 40, max(pa[1], pb[1]) + 41
            i0, j0 = max(i0, 0), max(j0, 0)
            h = np.nan_to_num(HAND[i0:i1, j0:j1].astype(np.float32), nan=50); d = D[i0:i1, j0:j1]
            costo = 1 + 4 * np.clip(h, 0, 10) + np.where(d > dmax, 1000, 0)
            ruta, _ = route_through_array(costo, (pa[0] - i0, pa[1] - j0), (pb[0] - i0, pb[1] - j0), fully_connected=True, geometric=True)
            xy = [transform * (j + j0 + 0.5, i + i0 + 0.5) for i, j in ruta]
            if len(xy) >= 2: out.append(LineString(xy).simplify(5))
        if pmax[k - 1] > alcanzado: alcanzado = pmax[k - 1]; ult = k
    return out
