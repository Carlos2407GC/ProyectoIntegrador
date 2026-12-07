# Ejemplo de rastreo Oro → Plata → Bronce

Generado con `python -m src.reporte_rastreo` (usa `linaje.rastrear`) sobre la ejecución `20261207T011150`.
Al mostrar el contenido crudo se oculta el usuario (`[oculto]`); el dato original permanece solo en Bronce.

## 1. Fila de Oro `actividad_clima_ciudad_dia`

| ciudad | fecha | n_posts | pct_posts_clima | temp_max_c | id_linaje | ingesta mín. | ingesta máx. |
|---|---|---|---|---|---|---|---|
| Colima | 2026-10-02 | 2 | 0.0 | 29.6 | `9f55afcdb06e5356` | 2026-12-07T00:44:10-06:00 | 2026-12-07T00:49:40-06:00 |

Archivos Bronce de origen: `data/bronze/clima/openmeteo_colima_2026-10_2026-11.json`, `data/bronze/reddit/reddit_export_legacy.csv`

| clave_plata | rol | bronce_archivo | bronce_ubicacion | fecha_ingesta | contenido_bronce |
|---|---|---|---|---|---|
| 1q004bf | registro | data/bronze/reddit/reddit_export_legacy.csv | linea 812 | 2026-12-07T00:49:40-06:00 | 1q004bf,r/Colima,[oculto],02/10/2026 05:25,¿Qué tal es vivir en Colima?,Ya reporté al municipio pero nada.,29,86%,10,"Colima, Col.", |
| 1q004bf | clima_diario | data/bronze/clima/openmeteo_colima_2026-10_2026-11.json | daily[1] | 2026-12-07T00:44:10-06:00 | {"time": "2026-10-02", "temperature_2m_max": 29.6, "temperature_2m_min": 22.1, "precipitation_sum": 1.7, "windspeed_10m_max": 15.6} |
| 1q0027b | registro | data/bronze/reddit/reddit_export_legacy.csv | linea 434 | 2026-12-07T00:49:40-06:00 | 1q0027b,r/Colima,[oculto],02/10/2026 18:27,Fotos del atardecer en Colima,Ya reporté al municipio pero nada.,9,,4,COLIMA,Noticia |
| 1q0027b | clima_diario | data/bronze/clima/openmeteo_colima_2026-10_2026-11.json | daily[1] | 2026-12-07T00:44:10-06:00 | {"time": "2026-10-02", "temperature_2m_max": 29.6, "temperature_2m_min": 22.1, "precipitation_sum": 1.7, "windspeed_10m_max": 15.6} |

## 2. Fila de Oro `clima_municipal_mes` (fuente geoespacial)

| municipio | zona_metro | mes | temp_max_media_c | anomalia_tmax_c | id_linaje |
|---|---|---|---|---|---|
| Coquimatlán | Colima | 2026-11 | 30.8 | 3.38 | `6b2dd7124b39614e` |

| clave_plata | rol | bronce_archivo | bronce_ubicacion | fecha_ingesta | contenido_bronce |
|---|---|---|---|---|---|
| 50627088B5887634213656\|2026-11 | limite_municipal | data/bronze/geo/geoBoundaries-MEX-ADM2_simplified.geojson | features[144] | 2026-12-07T01:02:51-06:00 | {"shapeName": "Coquimatlán", "shapeISO": "", "shapeID": "50627088B5887634213656", "shapeGroup": "MEX", "shapeType": "ADM2"} (+ geometría) |
| 50627088B5887634213656\|2026-11 | clima_mensual | data/bronze/clima_municipal/openmeteo_municipios_mensual_2026-10_2026-11.json | registros[5] | 2026-12-07T01:03:38-06:00 | {"shapeID": "50627088B5887634213656", "municipio": "Coquimatlán", "zona_metro": "Colima", "punto_consulta": [19.176, -103.9239], "celda_grid": [19.1564, -103.8735], "elev |

La huella `bronce_sha256` de cada referencia (en `data/oro/linaje/linaje_oro.parquet`) coincide con la registrada
en `data/bronze/_manifiesto_ingesta.json`; `linaje.verificar()` lo comprueba en cada ejecución.
