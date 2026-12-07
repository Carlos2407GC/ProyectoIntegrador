"""
E3 · Publicación del dataset curado (licencia CC BY 4.0).

Genera publicacion/observatorio-clima-urbano-mx/ con datos en CSV y Parquet (+ GeoJSON), diccionario de datos,
licencia, cita, sumas SHA-256 y un .zip listo para adjuntarse al Release `e3` de GitHub.

Componentes:
  datos/          REALES  · clima diario por ciudad, clima mensual por municipio (con geometría) y por zona metro
  sintetico/      SIMULADOS · indicadores de conversación en Reddit (solo para demostrar el pipeline)

Uso:  python -m src.publicar
"""
import hashlib
import json
import shutil
import zipfile
from datetime import date

import geopandas as gpd
import pandas as pd

from src import config as C

VERSION = "1.0.0"
NOMBRE = "observatorio-clima-urbano-mx"
DESTINO = C.RAIZ / "publicacion" / NOMBRE

DESCRIPCIONES = {
    "ciudad": "Zona metropolitana (Colima, Guadalajara, Ciudad de México, Monterrey)",
    "zona_metro": "Zona metropolitana a la que pertenece el municipio",
    "region": "Región (Occidente, Centro, Noreste)", "estado": "Entidad federativa",
    "fecha": "Día (hora local de México)", "mes": "Mes (AAAA-MM)",
    "temp_max_c": "Temperatura máxima diaria a 2 m (°C)", "temp_min_c": "Temperatura mínima diaria a 2 m (°C)",
    "lluvia_mm": "Precipitación diaria acumulada (mm)", "viento_max_kmh": "Viento máximo diario a 10 m (km/h)",
    "temp_max_suavizada": "Media móvil centrada de 3 días de temp_max_c (°C)",
    "nivel_temperatura": "Discretización de temp_max_c: fresco <22, templado 22-28, caluroso 28-32, muy caluroso ≥32 °C",
    "nivel_lluvia": "Discretización de lluvia: seco <0.5, ligera <5, moderada <20, fuerte ≥20 mm",
    "shapeID": "Identificador del municipio en geoBoundaries MEX ADM2", "municipio": "Nombre del municipio o alcaldía",
    "temp_max_media_c": "Media mensual de la temperatura máxima diaria (°C)",
    "temp_min_media_c": "Media mensual de la temperatura mínima diaria (°C)",
    "lluvia_total_mm": "Precipitación acumulada del mes (mm)", "dias_calor_30c": "Días del mes con máxima ≥ 30 °C",
    "temp_max_absoluta_c": "Temperatura máxima absoluta del mes (°C)", "dias_con_dato": "Días con dato en el mes",
    "elevacion_m": "Elevación de la celda del reanálisis (m)", "area_km2": "Área del municipio (km², EPSG:6372)",
    "lat_consulta": "Latitud del punto representativo consultado", "lon_consulta": "Longitud del punto representativo consultado",
    "celda_grid_id": "Celda del reanálisis que respondió (lat,lon)",
    "celda_compartida": "True si otro municipio usa la misma celda ese mes (limitación de resolución)",
    "dist_celda_municipio_km": "Distancia de la celda al polígono municipal (km; 0 = dentro)",
    "tmax_metro_ponderada": "Media de temp_max_media_c de la zona metro ponderada por área (°C)",
    "anomalia_tmax_c": "temp_max_media_c menos la media ponderada de su zona metro (°C)",
    "rango_relativo": "Discretización de la anomalía (mucho más fresco … mucho más cálido)",
    "n_municipios": "Municipios de la zona metro", "area_total_km2": "Área total de la zona metro (km²)",
    "tmax_ponderada_c": "Temperatura máxima media de la zona, ponderada por área (°C)",
    "tmax_min_municipal_c": "Menor temp_max_media_c entre municipios (°C)", "tmax_max_municipal_c": "Mayor temp_max_media_c entre municipios (°C)",
    "lluvia_media_mm": "Precipitación mensual media entre municipios (mm)", "dias_calor_max": "Máximo de días de calor entre municipios",
    "rango_termico_intraurbano_c": "tmax_max_municipal_c − tmax_min_municipal_c (°C)", "municipio_mas_calido": "Municipio con mayor temp_max_media_c",
    "n_posts": "Posts válidos (SINTÉTICO)", "posts_clima": "Posts cuyo título trata del clima (SINTÉTICO)",
    "pct_posts_clima": "Porcentaje de posts sobre clima (SINTÉTICO)", "score_mediano": "Mediana de votos (SINTÉTICO)",
    "comentarios_total": "Comentarios totales (SINTÉTICO)", "ratio_medio": "upvote_ratio medio (SINTÉTICO)",
    "baja_confianza": "True si la celda agrega menos de 5 posts (no interpretar sola)",
    "id_linaje": "Identificador de linaje (rastreable con src/linaje.py en el repositorio)",
}


def _clima_ciudad_dia():
    from src import integracion
    c = integracion.leer_clima()
    from src.limpieza import suavizar_clima
    from src.transformacion import discretizar
    c = suavizar_clima(c)
    c["region"] = c["ciudad"].map(lambda x: C.JERARQUIA_GEO[x][1])
    c["nivel_temperatura"] = pd.cut(c["temp_max_c"], [-1e9, 22, 28, 32, 1e9], right=False,
                                    labels=["fresco", "templado", "caluroso", "muy caluroso"]).astype(str)
    c["nivel_lluvia"] = pd.cut(c["lluvia_mm"], [-1e9, 0.5, 5, 20, 1e9], right=False,
                               labels=["seco", "ligera", "moderada", "fuerte"]).astype(str)
    return c[["region", "ciudad", "fecha", "temp_max_c", "temp_min_c", "temp_max_suavizada", "lluvia_mm",
              "viento_max_kmh", "nivel_temperatura", "nivel_lluvia"]].sort_values(["ciudad", "fecha"])


def _escribir(df, carpeta, nombre, filas_dicc, componente):
    carpeta.mkdir(parents=True, exist_ok=True)
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime("%Y-%m-%d")
    df.to_csv(carpeta / f"{nombre}.csv", index=False, encoding="utf-8")
    df.to_parquet(carpeta / f"{nombre}.parquet", index=False)
    for c in df.columns:
        filas_dicc.append({"archivo": f"{carpeta.name}/{nombre}", "componente": componente, "columna": c,
                           "tipo": str(df[c].dtype), "nulos": int(df[c].isna().sum()),
                           "descripcion": DESCRIPCIONES.get(c, "")})


def publicar():
    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    datos, sint = DESTINO / "datos", DESTINO / "sintetico"
    dicc = []

    _escribir(_clima_ciudad_dia(), datos, "clima_ciudad_dia", dicc, "real")
    mun = pd.read_parquet(C.ORO / "clima_municipal_mes.parquet")
    cols_mun = ["zona_metro", "shapeID", "municipio", "mes", "temp_max_media_c", "temp_min_media_c", "lluvia_total_mm",
                "dias_calor_30c", "temp_max_absoluta_c", "dias_con_dato", "elevacion_m", "area_km2", "lat_consulta",
                "lon_consulta", "celda_grid_id", "celda_compartida", "dist_celda_municipio_km", "tmax_metro_ponderada",
                "anomalia_tmax_c", "rango_relativo", "id_linaje"]
    _escribir(mun[cols_mun], datos, "clima_municipal_mes", dicc, "real")
    met = pd.read_parquet(C.ORO / "clima_metro_mes.parquet")
    _escribir(met[["zona_metro", "mes", "n_municipios", "area_total_km2", "tmax_ponderada_c", "tmax_min_municipal_c",
                   "tmax_max_municipal_c", "rango_termico_intraurbano_c", "municipio_mas_calido", "lluvia_media_mm",
                   "dias_calor_max", "id_linaje"]], datos, "clima_metro_mes", dicc, "real")
    geo = gpd.read_parquet(C.PLATA / "municipios_clima_plata.parquet")
    geo = geo[geo["mes"] == "2026-11"][["shapeID", "municipio", "zona_metro", "area_km2", "geometry"]]
    geo.to_file(datos / "municipios_metro.geojson", driver="GeoJSON")
    dicc += [{"archivo": "datos/municipios_metro.geojson", "componente": "real", "columna": c, "tipo": t, "nulos": 0,
              "descripcion": DESCRIPCIONES.get(c, "Polígono municipal (EPSG:4326), geoBoundaries 2012")}
             for c, t in [("shapeID", "str"), ("municipio", "str"), ("zona_metro", "str"), ("area_km2", "float"), ("geometry", "MultiPolygon")]]

    dia = pd.read_parquet(C.ORO / "actividad_clima_ciudad_dia.parquet")
    _escribir(dia[["region", "ciudad", "fecha", "n_posts", "posts_clima", "pct_posts_clima", "score_mediano",
                   "comentarios_total", "ratio_medio", "temp_max_c", "lluvia_mm", "baja_confianza", "id_linaje"]],
              sint, "actividad_reddit_ciudad_dia", dicc, "SINTÉTICO")
    obs = pd.read_parquet(C.ORO / "observatorio_ciudad_mes.parquet")
    _escribir(obs[["ciudad", "mes", "n_posts", "posts_clima", "pct_posts_clima", "score_mediano", "tmax_ponderada_c",
                   "rango_termico_intraurbano_c", "municipio_mas_calido", "baja_confianza", "id_linaje"]],
              sint, "observatorio_ciudad_mes", dicc, "SINTÉTICO")
    (sint / "LEEME_SINTETICO.txt").write_text(
        "ADVERTENCIA: los archivos de esta carpeta provienen de posts de Reddit SIMULADOS para demostrar el pipeline.\n"
        "No describen la conversación real en Reddit. No los use para conclusiones sobre personas o ciudades.\n", encoding="utf-8")

    pd.DataFrame(dicc).to_csv(DESTINO / "diccionario_datos.csv", index=False, encoding="utf-8")
    (DESTINO / "LICENSE.txt").write_text(f"""Observatorio de clima urbano en México (v{VERSION})
Copyright (c) {date.today().year} Proyecto Integrador ATD-2602, Grupo LCS2, TecNM Instituto Tecnológico de Colima

Este dataset se distribuye bajo la licencia Creative Commons Atribución 4.0 Internacional (CC BY 4.0).
Texto legal: https://creativecommons.org/licenses/by/4.0/legalcode.es

Usted puede copiar, redistribuir, adaptar y usar el material con cualquier propósito, siempre que dé crédito
de forma adecuada, enlace a la licencia e indique si realizó cambios.

Atribuciones obligatorias de las fuentes (también CC BY 4.0):
  - Datos meteorológicos: Open-Meteo.com (https://open-meteo.com), reanálisis ERA5 / ERA5-Land.
  - Límites municipales: geoBoundaries (Runfola et al., 2020), origen World Bank, municipios de México 2012.
""", encoding="utf-8")
    (DESTINO / "CITATION.cff").write_text(f"""cff-version: 1.2.0
message: "Si usa este dataset, cítelo así."
title: "Observatorio de clima urbano en México: clima diario y heterogeneidad térmica intraurbana en 4 zonas metropolitanas (oct-nov 2026)"
version: "{VERSION}"
date-released: "{date.today().isoformat()}"
license: CC-BY-4.0
type: dataset
authors:
  - name: "Proyecto Integrador ATD-2602, Grupo LCS2, TecNM Instituto Tecnológico de Colima"
repository-code: "https://github.com/Carlos2407GC/ProyectoIntegrador"
references:
  - type: dataset
    title: "Open-Meteo Historical Weather API"
    url: "https://open-meteo.com"
  - type: article
    title: "geoBoundaries: A global database of political administrative boundaries"
    authors: [{{name: "Runfola, D. et al."}}]
    year: 2020
    journal: "PLoS ONE"
""", encoding="utf-8")
    (DESTINO / "README.md").write_text(f"""# Observatorio de clima urbano en México · v{VERSION}

Clima diario de 4 zonas metropolitanas y clima mensual de sus 40 municipios (octubre-noviembre de 2026), con la
heterogeneidad térmica intraurbana de cada zona. Licencia **CC BY 4.0**.
Ficha técnica completa (*Datasheet for Datasets*): `docs/E3/datasheet.md` en el repositorio.

| Archivo | Filas | Componente |
|---|---|---|
| `datos/clima_ciudad_dia` (.csv/.parquet) | 244 | real |
| `datos/clima_municipal_mes` (.csv/.parquet) | 80 | real |
| `datos/clima_metro_mes` (.csv/.parquet) | 8 | real |
| `datos/municipios_metro.geojson` | 40 | real |
| `sintetico/actividad_reddit_ciudad_dia` | 244 | **SINTÉTICO** |
| `sintetico/observatorio_ciudad_mes` | 8 | **SINTÉTICO** |

Diccionario: `diccionario_datos.csv` · Integridad: `SHA256SUMS.txt` · Cita: `CITATION.cff` · Licencia: `LICENSE.txt`
""", encoding="utf-8")

    sumas = []
    for f in sorted(DESTINO.rglob("*")):
        if f.is_file() and f.name != "SHA256SUMS.txt":
            sumas.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(DESTINO).as_posix()}")
    (DESTINO / "SHA256SUMS.txt").write_text("\n".join(sumas) + "\n", encoding="utf-8")

    zip_ruta = DESTINO.parent / f"{NOMBRE}-v{VERSION}.zip"
    with zipfile.ZipFile(zip_ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(DESTINO.rglob("*")):
            if f.is_file():
                z.write(f, f"{NOMBRE}/{f.relative_to(DESTINO).as_posix()}")
    return DESTINO, zip_ruta, len(dicc)


if __name__ == "__main__":
    d, z, n = publicar()
    print("publicado:", d, "|", z.name, "|", n, "columnas documentadas")
