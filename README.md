# Río San Juan · Visor satelital

Visor web de imágenes satelitales y agua observada del río San Juan (San Juan, Argentina) y sus afluentes: Castaño, Blanco, de los Patos y
Calingasta, los embalses Caracoles, Punta Negra y Ullum, y el río aguas abajo de Ullum hasta Encón.

**Ver el visor:** https://sanjuanminero.github.io/deshielo-rio-san-juan/ · https://deshielo-rio-san-juan.pages.dev

## Qué permite

- **Imagen satelital:** elegir cualquier pasada de Sentinel-2 (óptica, 10 m) o Sentinel-1 (radar, ve con nubes). La lista se consulta en el
  momento: una imagen nueva aparece sola cuando se publica. Se puede ver en color natural, infrarrojo o resaltando el agua.
- **Agua observada:** el agua detectada en cada fecha, o lo más reciente que se vio en cada lugar.
- **Antes y después:** dos fechas con cortina o como cambio (agua nueva, igual o que se retiró), con la superficie por tramo.
- **Superficie de agua en el tiempo** en 18 tramos del río.
- **Caminos:** acceso a Casposo, a Los Azules, a El Pachón y rutas.
- **Modelación de referencia:** apagada por defecto en el control de capas.

## Cómo se detecta el agua

Índice MNDWI (verde e infrarrojo de onda corta) de Sentinel-2 L2A, con el umbral ajustado en cada imagen. Se descartan nubes, nieve, sombras del
relieve y lo que está a más de 5 o 6 m sobre el río (Copernicus GLO-30). El píxel es de 10 m: los brazos más angostos pueden no verse. Lo que no se
ve queda marcado como tal y no se cuenta como seco.

Radar: comparación por kilómetro del cauce contra una imagen del río seco de la misma órbita, entre Ullum y Caucete.

## Archivos

| Ruta | Contenido |
|---|---|
| `js/capas.js` | Lectura de las imágenes COG de AWS en el navegador y dibujo del agua |
| `js/visor.js` | Aplicación |
| `datos/agua/AAAAMMDD.json` | Agua detectada y zonas que no se ven, por fecha |
| `datos/agua/reciente.json` | Lo más reciente en cada lugar |
| `datos/agua/indice.json` | Superficie de agua y parte visible, por tramo y fecha |
| `teselas/` | Modelación de referencia |

La versión anterior, con la modelación hidráulica completa (escenarios, impacto y calibración), está en la rama `modelacion-v14`.

## Fuentes

Contiene datos modificados de Copernicus Sentinel (ESA) vía Earth Search (Element 84, AWS) y Microsoft Planetary Computer. Caminos, embalses y
diques: © colaboradores de OpenStreetMap (ODbL); rutas del valle: Instituto Geográfico Nacional. Terreno: Copernicus GLO-30. Fondo: Esri World Imagery. Librerías: Leaflet, geotiff.js, geojson-vt.
Detección y visor: © 2026 DAMS S.R.L. Información orientativa: no reemplaza los avisos oficiales.
