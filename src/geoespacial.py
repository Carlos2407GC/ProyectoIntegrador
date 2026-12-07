"""
E2 · Fuente especializada geoespacial.

Bronce:  geoBoundaries MEX ADM2 (límites municipales, CC BY 4.0) +
         Open-Meteo: resumen mensual de clima en el punto representativo de cada municipio.
Plata:   municipios de las 4 zonas metropolitanas con geometría, área (EPSG:6372) y clima mensual,
         validados con Pandera (lo inválido va a cuarentena).
Oro:     clima municipal con anomalía respecto a su zona metro, resumen metro-mes
         (heterogeneidad térmica intraurbana) y mapas.
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pandera.pandas as pa
from shapely.geometry import Point

from src import config as C
from src.integracion import _rel


# ------------------------------------------------------------------ lectura Bronce
def cargar_municipios():
    """E3: el GeoJSON nacional (17 MB, 2,457 municipios) se parsea solo si cambió; el resultado filtrado
    se guarda en data/cache/ con la huella SHA-256 del archivo Bronce como clave."""
    from src import ingesta
    huella = ingesta.sha256(C.GEO_MUNICIPIOS)
    cache = C.DATA / "cache" / f"municipios_metro_{huella[:16]}.parquet"
    if cache.exists():
        return gpd.read_parquet(cache)
    g = gpd.read_file(C.GEO_MUNICIPIOS, columns=["shapeName", "shapeID"])
    g["bronce_archivo"] = _rel(C.GEO_MUNICIPIOS)
    g["bronce_indice"] = g.index                                     # posición del Feature en el GeoJSON
    rep = g.geometry.representative_point()
    partes = []
    for zona, nombres in C.ZONAS_METRO.items():
        x0, y0, x1, y1 = C.CAJAS_METRO[zona]
        caja = (rep.x > x0) & (rep.x < x1) & (rep.y > y0) & (rep.y < y1)
        sub = g[caja & g["shapeName"].isin(nombres)].copy()
        faltan = set(nombres) - set(sub["shapeName"])
        if faltan:
            raise ValueError(f"{zona}: municipios no encontrados en geoBoundaries: {faltan}")
        sub["zona_metro"] = zona
        partes.append(sub)
    out = gpd.GeoDataFrame(pd.concat(partes, ignore_index=True), crs=g.crs)
    cache.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(cache, index=False)
    return out


def cargar_clima_municipal():
    doc = json.loads(C.CLIMA_MUNICIPAL.read_text(encoding="utf-8"))
    df = pd.DataFrame(doc["registros"])
    df["clima_bronce_archivo"] = _rel(C.CLIMA_MUNICIPAL)
    df["clima_bronce_posicion"] = df.index                           # posición en la lista "registros"
    df["extraido_en"] = doc["extraido_en"]
    return df


# ------------------------------------------------------------------ integración espacial
def integrar(municipios, clima):
    """Une límites y clima por shapeID y valida espacialmente la consulta:
    - el punto de consulta debe caer dentro de su municipio (point-in-polygon)
    - se mide la distancia de la celda del reanálisis al municipio (resolución del modelo)."""
    m = municipios[["shapeID", "shapeName", "bronce_archivo", "bronce_indice", "geometry"]].rename(
        columns={"shapeName": "municipio_geo"})
    df = clima.merge(m, on="shapeID", how="left", validate="many_to_one", indicator=True)
    df["municipio_coincide"] = df["municipio"] == df["municipio_geo"]
    df = gpd.GeoDataFrame(df, geometry="geometry", crs=municipios.crs)
    metrico = df.to_crs(C.CRS_METRICO)
    df["area_km2"] = (metrico.area / 1e6).round(2)
    pc = gpd.GeoSeries([Point(lon, lat) for lat, lon in df["punto_consulta"]], crs=4326)
    celda = gpd.GeoSeries([Point(lon, lat) for lat, lon in df["celda_grid"]], crs=4326)
    df["punto_dentro_municipio"] = [geom.contains(p) for geom, p in zip(df.geometry, pc)]
    df["dist_celda_municipio_km"] = (metrico.geometry.distance(celda.to_crs(C.CRS_METRICO), align=False) / 1000).round(2).values
    df["celda_grid_id"] = [f"{la:.4f},{lo:.4f}" for la, lo in df["celda_grid"]]
    df["celda_compartida"] = df.groupby(["mes", "celda_grid_id"])["shapeID"].transform("count") > 1
    df["lat_consulta"] = [p[0] for p in df["punto_consulta"]]
    df["lon_consulta"] = [p[1] for p in df["punto_consulta"]]
    return df.drop(columns=["punto_consulta", "celda_grid", "_merge"])


esquema_geo = pa.DataFrameSchema(
    {
        "shapeID": pa.Column(str, nullable=False),
        "municipio": pa.Column(str, nullable=False),
        "municipio_coincide": pa.Column(bool, pa.Check.eq(True, error="nombre del clima ≠ nombre del límite")),
        "zona_metro": pa.Column(str, pa.Check.isin(list(C.ZONAS_METRO))),
        "mes": pa.Column(str, pa.Check.isin(["2026-10", "2026-11"])),
        "temp_max_media_c": pa.Column(float, pa.Check.in_range(-5, 45)),
        "temp_min_media_c": pa.Column(float, pa.Check.in_range(-15, 35)),
        "lluvia_total_mm": pa.Column(float, pa.Check.in_range(0, 2000)),
        "dias_calor_30c": pa.Column(int, pa.Check.in_range(0, 31)),
        "dias_con_dato": pa.Column(int, pa.Check.isin([30, 31], error="mes incompleto")),
        "elevacion_m": pa.Column(float, pa.Check.in_range(-10, 5600)),
        "area_km2": pa.Column(float, pa.Check.gt(0)),
        "punto_dentro_municipio": pa.Column(bool, pa.Check.eq(True, error="punto de consulta fuera del municipio")),
        "dist_celda_municipio_km": pa.Column(float, pa.Check.le(15, error="celda del reanálisis a más de 15 km")),
    },
    checks=pa.Check(lambda d: d["temp_max_media_c"] >= d["temp_min_media_c"], error="tmax < tmin"),
    strict=False, name="puerta_geo",
)


# ------------------------------------------------------------------ Oro
def oro_municipal(plata_geo):
    """Clima municipal con anomalía térmica respecto a la media (ponderada por área) de su zona metro."""
    d = plata_geo.copy()
    media = d.groupby(["zona_metro", "mes"]).apply(
        lambda g: np.average(g["temp_max_media_c"], weights=g["area_km2"]), include_groups=False).rename("tmax_metro_ponderada")
    d = d.join(media, on=["zona_metro", "mes"])
    d["anomalia_tmax_c"] = (d["temp_max_media_c"] - d["tmax_metro_ponderada"]).round(2)
    d["rango_relativo"] = pd.cut(d["anomalia_tmax_c"], [-np.inf, -2, -0.5, 0.5, 2, np.inf],
                                 labels=["mucho más fresco", "más fresco", "similar", "más cálido", "mucho más cálido"]).astype(str)
    return d


def oro_metro(oro_mun):
    g = oro_mun.groupby(["zona_metro", "mes"])
    r = g.agg(n_municipios=("shapeID", "count"), area_total_km2=("area_km2", "sum"),
              tmax_ponderada_c=("tmax_metro_ponderada", "first"),
              tmax_min_municipal_c=("temp_max_media_c", "min"), tmax_max_municipal_c=("temp_max_media_c", "max"),
              lluvia_media_mm=("lluvia_total_mm", "mean"), dias_calor_max=("dias_calor_30c", "max")).reset_index()
    r["rango_termico_intraurbano_c"] = (r["tmax_max_municipal_c"] - r["tmax_min_municipal_c"]).round(2)
    idx = oro_mun.groupby(["zona_metro", "mes"])["temp_max_media_c"].idxmax()
    r["municipio_mas_calido"] = oro_mun.loc[idx, "municipio"].values
    return r.round(2)
