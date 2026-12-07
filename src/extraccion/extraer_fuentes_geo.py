"""
E2 · Extracción de la fuente geoespacial hacia Bronce (se ejecuta una vez por lote).

1. geoBoundaries MEX ADM2 simplificado (CC BY 4.0) y sus metadatos.
2. Open-Meteo Historical Weather API: UNA solicitud multi-punto con el punto representativo de cada
   municipio de las zonas metro; se guarda el resumen mensual por municipio con la URL exacta y la
   marca de tiempo de extracción.

Respeta los términos de uso: sin credenciales, < 10 solicitudes por corrida (límite gratuito:
< 10,000/día, 600/min), User-Agent identificable y sin rastreo de páginas (robots.txt).

Uso:  python -m src.extraccion.extraer_fuentes_geo
"""
import json
from datetime import datetime, timezone

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

from src import config as C

UA = {"User-Agent": "TecNM-ITColima-ATD2602-ProyectoIntegrador/0.2 (fines educativos)"}
GB = "https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/MEX/ADM2/"
INICIO, FIN = "2026-10-01", "2026-11-30"


def descargar_geoboundaries():
    for nombre, destino in [("geoBoundaries-MEX-ADM2_simplified.geojson", C.GEO_MUNICIPIOS),
                            ("geoBoundaries-MEX-ADM2-metaData.json", C.GEO_METADATOS)]:
        if destino.exists():
            print("ya existe (Bronce es inmutable):", destino.name)
            continue
        r = requests.get(GB + nombre, headers=UA, timeout=120)
        r.raise_for_status()
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r.content)


def extraer_clima_municipal():
    from src.geoespacial import cargar_municipios
    mun = cargar_municipios()
    pts = mun.geometry.representative_point()
    lat = ",".join(f"{y:.4f}" for y in pts.y)
    lon = ",".join(f"{x:.4f}" for x in pts.x)
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude=" + lat + "&longitude=" + lon +
           f"&start_date={INICIO}&end_date={FIN}&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
           "&timezone=America%2FMexico_City")
    respuesta = requests.get(url, headers=UA, timeout=120)
    respuesta.raise_for_status()
    registros = []
    for (_, m), p, o in zip(mun.iterrows(), pts, respuesta.json()):
        d = pd.DataFrame(o["daily"])
        d["mes"] = d["time"].str[:7]
        base = {"shapeID": m.shapeID, "municipio": m.shapeName, "zona_metro": m.zona_metro,
                "punto_consulta": [round(p.y, 4), round(p.x, 4)],
                "celda_grid": [round(o["latitude"], 4), round(o["longitude"], 4)], "elevacion_m": o["elevation"]}
        for mes, g in d.groupby("mes"):
            registros.append({**base, "mes": mes,
                              "temp_max_media_c": round(g.temperature_2m_max.mean(), 1),
                              "temp_min_media_c": round(g.temperature_2m_min.mean(), 1),
                              "lluvia_total_mm": round(g.precipitation_sum.sum(), 1),
                              "dias_calor_30c": int((g.temperature_2m_max >= 30).sum()),
                              "temp_max_absoluta_c": float(g.temperature_2m_max.max()),
                              "dias_con_dato": int(g.temperature_2m_max.notna().sum())})
    doc = {"fuente": "Open-Meteo Historical Weather API (ERA5/ERA5-Land reanálisis)", "licencia": "CC BY 4.0",
           "url_solicitud": url, "metodo": f"GET (una solicitud multi-punto, {len(mun)} ubicaciones)",
           "extraido_en": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "nota": "Resumen mensual calculado en el momento de la extracción a partir de la respuesta diaria.",
           "registros": registros}
    destino = C.BRONZE / "clima_municipal" / f"openmeteo_municipios_mensual_{INICIO[:7]}_{FIN[:7]}.json"
    if destino.exists():
        raise FileExistsError(f"{destino} ya existe: Bronce es inmutable, use otro nombre de lote")
    destino.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("escrito", destino)


if __name__ == "__main__":
    descargar_geoboundaries()
    extraer_clima_municipal()
