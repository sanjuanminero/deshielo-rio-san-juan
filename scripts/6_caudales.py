# -*- coding: utf-8 -*-
"""Visor web · paso 6: caudales informados en los aforos -> datos/caudales.json (los dibuja js/aforos.js).
Sólo valores publicados, con fecha y fuente; los días sin dato quedan vacíos. o=1 oficial (Hidráulica/COPRE), o=0 no oficial.
SNIH (aforos 11205, 11206, 11211, 11213) se consultó el 18/12/2026: no tiene nada posterior al 30/06/2026. Textos en HIDRO/prensa_dic."""
import json, os
U = dict(z="https://www.0264noticias.com.ar/noticias/2026/12/10/120222-un-especialista-advierte-por-un-extraordinario-deshielo-y-aumento-de-caudales-desde-el-16-en-calingasta-e-iglesia",
         v="https://tiempodesanjuan.com/politica/calingasta-sigue-en-vilo-no-llego-el-pico-de-agua-anunciado-pero-el-municipio-ya-se-equipa-por-si-hay-que-evacuar_1797509262",
         d="http://www.tiempodesanjuan.com/san-juan/el-rio-san-juan-ya-trae-20-veces-mas-agua-de-lo-habitual-y-pone-a-prueba-todo-el-sistema-hidrico_1796217735",
         p="https://diariolaprovinciasj.com/sociedad/historico-el-rio-los-patos-alcanzo-un-caudal-de-600-metros-cubicos-por-segundo-en-calingasta-405515/",
         e="https://www.ecodelviento.com.ar/locales/2026/12/09/alerta-por-nevadas-en-san-juan-vigilan-el-impacto-en-el-caudal-historico-de-los-rios/",
         g="https://diariolaventana.com.ar/por-el-deshielo-el-rio-san-juan-podria-alcanzar-los-800-m%c2%b3-s-y-avanzar-hasta-caucete/",
         c="https://energia-san-juan.pages.dev")
# CAMMESA, «Situación de cuencas hidráulicas» (vía el tablero Energía San Juan de DAMS): caudal aguas abajo de Quebrada de Ullum.
# Al río le queda eso menos lo que toman los canales: ~43 m³/s (cuadra con los valores de Hidráulica del 23/11, 2/12 y 8/12).
CAM = {9: 90, 10: 90, 11: 86, 14: 100, 15: 79, 16: 100, 17: 100}
D = lambda f, q, s="", o=1, q2=None: dict(f="2026-" + f, q=q, o=o, s=s, **({"q2": q2} if q2 else {}))
cop = "Mayor valor del día, Hidráulica y COPRE"
A = {
 "Aforo Los Patos en La Plateada (11206)": dict(
    titulo="Caudal informado", serie=[D("12-%02d" % d, q, cop) for d, q in zip(range(1, 9), (386.78, 399.33, 483.14, 535.41, 551.65, 540.91, 600, 580))] +
          [D("12-16", 250, "Intendente de Calingasta, por aforos de empresas mineras: unos 250, hasta 300", 0, 300)],
    nota="Último dato medido: 580 m³/s el 8/12. El 16/12 el intendente habló de 250 a 300 (no oficial) y el 21/12 Hidráulica, de unos 380 en Los Patos (ver el aforo de Calingasta).",
    fuentes=[["0264 Noticias, 10/12", U["z"]], ["Tiempo de San Juan, 17/12", U["v"]]]),
 "Aforo Los Patos en Calingasta (11213)": dict(
    titulo="Caudal informado", serie=[D("12-21", 380, "Los Patos: unos 380 (Ginestar, Hidráulica, en radio)")], nota="Sin mediciones publicadas; el 21/12 el director de Hidráulica habló de unos 380 m³/s en Los Patos. Acá pasa lo de La Plateada más el río Calingasta, que no tiene aforo: en el modelo se estima por el área de su cuenca.", fuentes=[["Diario La Ventana, 21/12", U["g"]]]),
 "Aforo San Juan en Km 101 (11211)": dict(
    titulo="Río San Juan, caudal informado", serie=[D("12-02", 350, "Promedio diario del río San Juan, con picos de 400 (Hidráulica)"), D("12-08", 500, "Cerca de 500 en la formación del río San Juan (Hidráulica)"), D("12-21", 400, "Unos 400; venía de 600 (Ginestar, Hidráulica, en radio)")],
    nota="No se mide en este punto desde mediados de noviembre. Las barras son lo que Hidráulica informó para el río San Juan. Acá se suman Los Patos, el Calingasta y el Castaño.",
    fuentes=[["Tiempo de San Juan, 2/12", U["d"]], ["Diario La Provincia, 8/12", U["p"]], ["Tiempo de San Juan, 17/12", U["v"]]]),
 "Dique Ignacio de la Roza": dict(
    titulo="Agua que se larga al río", serie=[D("12-02", 20, "Sube de 15 a 20 (Hidráulica)"), D("12-05", 25, "Antes de los aumentos del domingo, lunes y martes (Ginestar)")] +
          [D("12-%02d" % d, q, "Sube 5 m³/s por día (Ginestar)") for d, q in ((6, 30), (7, 35), (8, 40))] +
          [D("12-%02d" % d, e - 43, "Estimado: %d que salen de Ullum (CAMMESA) menos ~43 de canales" % e, 0) for d, e in CAM.items()] +
          [D("12-21", 100, "Más de 100 entre el dique y el puente de Albardón (Ginestar, en radio)")],
    nota="Hidráulica informó 40 m³/s el 8/12 y más de 100 el 21/12. Entre medio, estimado con CAMMESA: lo que sale de Ullum menos lo que toman los canales. CAMMESA no tiene datos después del 17/12.",
    fuentes=[["Tiempo de San Juan, 2/12", U["d"]], ["Eco del Viento, 9/12", U["e"]], ["CAMMESA (tablero Energía San Juan)", U["c"]], ["Diario La Ventana, 21/12", U["g"]]])}
json.dump(dict(desde="2026-12-02", hasta="2026-12-21", consulta="21/12/2026", aforos=A), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos", "caudales.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("caudales.json:", {k[:30]: len(v["serie"]) for k, v in A.items()})
