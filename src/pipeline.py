"""
Orquestador E1: Bronce -> (integración) -> Puerta de Calidad -> limpieza -> Plata -> Oro.

Uso:  python -m src.pipeline
"""
import json
import logging
import time
from datetime import datetime

import numpy as np
import pandas as pd

from src import calidad, config as C, geoespacial, reporte_rastreo, ingesta, integracion, limpieza, linaje, mapas, transformacion

for d in (C.PLATA, C.ORO, C.CUARENTENA, C.REPORTES, C.LINAJE, C.RAIZ / "docs" / "E2" / "mapas", C.RAIZ / "docs" / "E2" / "reportes"):
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                    handlers=[logging.FileHandler(C.REPORTES / "ejecucion_pipeline.log", mode="w", encoding="utf-8"),
                              logging.StreamHandler()])
log = logging.getLogger("e1")

COLUMNAS_PLATA = list(calidad.esquema_plata.columns)
CATEGORICAS = ["fuente", "fuentes_origen", "subreddit", "ciudad", "estado", "region", "flair", "franja_horaria",
               "periodo_dia", "dia_semana", "tipo_dia", "mes", "nivel_temperatura", "nivel_lluvia", "nivel_popularidad",
               "bronce_archivo", "clima_bronce_archivo", "fecha_ingesta", "id_ejecucion"]


def ejecutar():
    t0 = time.time()
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    resumen = {"run_id": run_id}
    log.info("=== Pipeline E1+E2 | run %s ===", run_id)

    # ---------------------------------------------------------------- 0. Manifiesto de ingesta (integridad Bronce)
    man = ingesta.registrar_bronce()["archivos"]
    log.info("Manifiesto Bronce: %d archivos registrados, huellas SHA-256 verificadas", len(man))

    # ---------------------------------------------------------------- 1. Ingesta Bronce
    integracion.LINEAS_INVALIDAS.clear()
    api, legacy, clima = integracion.leer_api(), integracion.leer_legacy(), integracion.leer_clima()
    ilegibles = pd.DataFrame(integracion.LINEAS_INVALIDAS)
    if len(ilegibles):
        log.warning("Bronce: %d líneas ilegibles enviadas a cuarentena", len(ilegibles))
    log.info("Bronce: API=%d registros | CSV legacy=%d | clima=%d ciudad-día", len(api), len(legacy), len(clima))
    resumen["bronce"] = {"api": len(api), "legacy_csv": len(legacy), "clima_ciudad_dia": len(clima)}

    # ---------------------------------------------------------------- 2. Integración
    posts, conflictos = integracion.integrar(api, legacy)
    conflictos.to_csv(C.REPORTES / "conflictos_integracion.csv", index=False)
    n_conf_ciudad = int(legacy["conflicto_ciudad"].sum())
    log.info("Integración: %d posts únicos | %d ids en ambas fuentes | %d conflictos de valor | %d ciudades capturadas distinto al subreddit",
             len(posts), int((posts["fuentes_origen"] == "api+legacy_csv").sum()), len(conflictos), n_conf_ciudad)
    clima = limpieza.suavizar_clima(clima)
    posts = integracion.unir_clima(posts, clima)
    posts["fecha_ingesta"] = posts["bronce_archivo"].map(lambda a: man.get(a, {}).get("fecha_ingesta"))
    posts["id_ejecucion"] = run_id
    resumen["integracion"] = {"posts_unicos": len(posts),
                              "en_ambas_fuentes": int((posts["fuentes_origen"] == "api+legacy_csv").sum()),
                              "conflictos_valor": len(conflictos),
                              "conflictos_por_campo": conflictos["campo"].value_counts().to_dict() if len(conflictos) else {},
                              "ciudad_texto_vs_subreddit": n_conf_ciudad}

    # ---------------------------------------------------------------- 3. Puerta de Calidad
    validos, cuarentena, rep = calidad.puerta_de_calidad(posts)
    archivo_q = C.CUARENTENA / f"cuarentena_{run_id}.csv"
    if len(ilegibles):
        cuarentena = pd.concat([cuarentena, ilegibles.assign(etapa="lectura_bronce")], ignore_index=True)
        rep["cuarentena"] += len(ilegibles)
        rep["fallos_por_regla"]["lectura · línea Bronce ilegible"] = len(ilegibles)
    rep["recuperados_por_respaldo"] = int((posts["respaldo_campo"].fillna("") != "").sum())
    cuarentena.to_csv(archivo_q, index=False)
    cuarentena.to_csv(C.CUARENTENA / "cuarentena_ultima.csv", index=False)
    log.info("Puerta de Calidad: %d válidos | %d a cuarentena (%s) | conservación=%s",
             rep["validos"], rep["cuarentena"], archivo_q.name, rep["conservacion_ok"])
    for regla, n in rep["fallos_por_regla"].items():
        log.info("   regla violada · %s -> %d registros", regla, n)
    assert rep["conservacion_ok"], "Se perdieron registros en la puerta de calidad"
    resumen["puerta_calidad"] = rep

    df = validos.copy()
    df["post_id"] = df["post_id"].astype(str)
    df["longitud_titulo"] = df["titulo"].str.len().astype("int64")
    df["es_tema_clima"] = df["titulo"].str.lower().str.contains(C.REGEX_CLIMA, regex=True)

    # ---------------------------------------------------------------- 4. Faltantes
    df["log_score"] = np.log1p(df["score"])
    df.loc[df["texto"].isin(["[removed]", "[deleted]"]), "texto"] = np.nan   # marcador de Reddit = dato ausente
    perfil = limpieza.perfil_faltantes(df, ["upvote_ratio", "num_comentarios", "texto", "autor_hash", "flair"])
    perfil.to_csv(C.REPORTES / "perfil_faltantes.csv")
    diag = {}
    # num_comentarios solo puede faltar en la API (el CSV siempre lo trae): se diagnostica dentro de esa fuente
    for var, sub, num, cat in [("num_comentarios", df["fuente"] == "api", ["log_score", "upvote_ratio", "longitud_titulo"], ["ciudad"]),
                               ("upvote_ratio", slice(None), ["log_score", "longitud_titulo"], ["fuente"]),
                               ("texto", slice(None), ["log_score", "upvote_ratio", "longitud_titulo"], ["fuente"])]:
        pruebas, auc = limpieza.diagnosticar_mecanismo(df.loc[sub], var, num, cat)
        pruebas.to_csv(C.REPORTES / f"diagnostico_faltantes_{var}.csv", index=False)
        diag[var] = {"auc_logistica": round(float(auc), 3), "p_valores": pruebas.set_index("predictor")["p_valor"].round(4).to_dict()}
        log.info("Faltantes %-16s %5.2f%% | AUC ausencia=%.3f | p=%s", var, perfil.loc[var, "% faltante"], auc,
                 diag[var]["p_valores"])
    df = limpieza.imputar(df.drop(columns="log_score"))
    resumen["faltantes"] = {"perfil_pct": perfil["% faltante"].to_dict(), "diagnostico": diag,
                            "imputados": {"num_comentarios": int(df["num_comentarios_imputado"].sum()),
                                          "upvote_ratio": int(df["upvote_ratio_imputado"].sum()),
                                          "texto_eliminado_marcado": int(df["texto_eliminado"].sum())}}

    # ---------------------------------------------------------------- 5. Atípicos
    df, limites = limpieza.tratar_atipicos(df)
    at = {"iqr_log_score": int(df["atipico_iqr_score"].sum()),
          "z_robusto_comentarios": int(df["atipico_z_robusto_comentarios"].sum()),
          "isolation_forest": int(df["anomalia_iforest"].sum()),
          "coinciden_3_metodos": int((df["atipico_iqr_score"] & df["atipico_z_robusto_comentarios"] & df["anomalia_iforest"]).sum()),
          "limites": limites}
    log.info("Atípicos: IQR=%d | Z robusto=%d | IsolationForest=%d | en los 3=%d (se conservan y marcan)",
             at["iqr_log_score"], at["z_robusto_comentarios"], at["isolation_forest"], at["coinciden_3_metodos"])
    resumen["atipicos"] = at

    # ---------------------------------------------------------------- 6. Transformación
    df = transformacion.normalizar(df)
    df = transformacion.discretizar(df)
    df["score"] = df["score"].astype("int64")
    df["bronce_linea"] = df["bronce_linea"].astype("int64")
    df["clima_bronce_posicion"] = df["clima_bronce_posicion"].astype("int64")
    df["respaldo_campo"] = df["respaldo_campo"].replace("", None)
    for c in ["autor_hash", "texto", "flair", "respaldo_campo"]:
        df[c] = df[c].astype(object).where(df[c].notna(), None)
    df["texto_eliminado"] = df["texto_eliminado"].astype(bool)
    df["es_tema_clima"] = df["es_tema_clima"].astype(bool)

    # ---------------------------------------------------------------- 7. Reducción (selección)
    sel = transformacion.seleccionar_variables(df[["score", "score_winsor", "num_comentarios", "upvote_ratio",
                                                   "longitud_titulo", "temp_max_c", "temp_min_c", "temp_max_suavizada",
                                                   "lluvia_mm", "viento_max_kmh"]])
    log.info("Selección de variables: baja varianza=%s | pares |rho|>0.9=%s", sel["baja_varianza"], sel["pares_correlacionados"])
    resumen["reduccion"] = {"seleccion": {"baja_varianza": sel["baja_varianza"],
                                          "pares_correlacionados": [list(p) for p in sel["pares_correlacionados"]]}}

    # ---------------------------------------------------------------- 8. Contrato Plata
    plata = df[COLUMNAS_PLATA].sort_values("creado_local").reset_index(drop=True)
    calidad.validar_contrato_plata(plata)
    # E3: tipos categóricos para columnas de baja cardinalidad (menos memoria en Plata y en Parquet)
    resumen["memoria_plata_mb"] = {"objeto": round(plata.memory_usage(deep=True).sum() / 1e6, 3)}
    for c in CATEGORICAS:
        plata[c] = plata[c].astype("category")
    resumen["memoria_plata_mb"]["categorica"] = round(plata.memory_usage(deep=True).sum() / 1e6, 3)
    plata.to_parquet(C.PLATA / "posts_clima_plata.parquet", index=False)
    log.info("Plata: %d filas x %d columnas -> posts_clima_plata.parquet (contrato estricto OK)", *plata.shape)
    resumen["plata"] = {"filas": len(plata), "columnas": plata.shape[1]}

    # ---------------------------------------------------------------- 9. Oro (posts) + linaje
    filas_lin = []
    dia, sem = transformacion.agregar_oro(plata)
    plata_m = plata.assign(mes_clave=plata["fecha"].dt.strftime("%Y-%m"),
                           fecha_txt=plata["fecha"].dt.strftime("%Y-%m-%d"),
                           semana_txt=plata["semana_iso"].astype(str))
    dia["id_linaje"] = [linaje.id_linaje("oro_actividad_ciudad_dia", c, f.strftime("%Y-%m-%d")) for c, f in zip(dia["ciudad"], dia["fecha"])]
    sem["id_linaje"] = [linaje.id_linaje("oro_actividad_ciudad_semana", c, str(w)) for c, w in zip(sem["ciudad"], sem["semana_iso"])]
    _, f1 = linaje.refs_posts(plata_m, "oro_actividad_ciudad_dia", ["ciudad", "fecha_txt"]); filas_lin.append(f1)
    _, f2 = linaje.refs_posts(plata_m, "oro_actividad_ciudad_semana", ["ciudad", "semana_txt"]); filas_lin.append(f2)
    muestra = transformacion.muestra_estratificada(plata)
    muestra.to_parquet(C.PLATA / "muestra_estratificada_30pct.parquet", index=False)

    # ---------------------------------------------------------------- 10. Fuente geoespacial (E2)
    mun, cm = geoespacial.cargar_municipios(), geoespacial.cargar_clima_municipal()
    geo = geoespacial.integrar(mun, cm)
    geo_ok, geo_q, rep_geo = calidad.puerta_de_calidad(geo.drop(columns="geometry"), geoespacial.esquema_geo, etapa="geo")
    geo_q.to_csv(C.CUARENTENA / f"cuarentena_geo_{run_id}.csv", index=False)
    plata_geo = geo.loc[geo_ok.index] if len(geo_q) == 0 else geo[~geo.index.isin(geo_q.index)]
    plata_geo = plata_geo.assign(fecha_ingesta=plata_geo["clima_bronce_archivo"].map(lambda a: man[a]["fecha_ingesta"]),
                                 id_ejecucion=run_id)
    plata_geo.to_parquet(C.PLATA / "municipios_clima_plata.parquet", index=False)
    log.info("Geo: %d municipios x 2 meses | puerta: %d válidos, %d cuarentena | celdas compartidas=%d | dist. máx celda=%.1f km",
             plata_geo["shapeID"].nunique(), rep_geo["validos"], rep_geo["cuarentena"],
             int(plata_geo["celda_compartida"].sum()), plata_geo["dist_celda_municipio_km"].max())
    oro_mun = geoespacial.oro_municipal(plata_geo)
    oro_mun["id_linaje"] = [linaje.id_linaje("oro_clima_municipal_mes", s_, m_) for s_, m_ in zip(oro_mun["shapeID"], oro_mun["mes"])]
    _, f3 = linaje.refs_geo(plata_geo, "oro_clima_municipal_mes", ["shapeID", "mes"]); filas_lin.append(f3)
    oro_met = geoespacial.oro_metro(oro_mun)
    oro_met["id_linaje"] = [linaje.id_linaje("oro_clima_metro_mes", z, m_) for z, m_ in zip(oro_met["zona_metro"], oro_met["mes"])]
    _, f4 = linaje.refs_geo(plata_geo, "oro_clima_metro_mes", ["zona_metro", "mes"]); filas_lin.append(f4)

    # Observatorio integrado ciudad-mes: conversación (Reddit) + clima intraurbano (geo)
    obs = (plata_m.groupby(["ciudad", "mes_clave"])
           .agg(n_posts=("post_id", "count"), posts_clima=("es_tema_clima", "sum"), score_mediano=("score", "median"))
           .reset_index().rename(columns={"mes_clave": "mes"}))
    obs["pct_posts_clima"] = (100 * obs["posts_clima"] / obs["n_posts"]).round(1)
    obs = obs.merge(oro_met.drop(columns="id_linaje"), left_on=["ciudad", "mes"], right_on=["zona_metro", "mes"], how="left").drop(columns="zona_metro")
    obs["id_linaje"] = [linaje.id_linaje("oro_observatorio_ciudad_mes", c, m_) for c, m_ in zip(obs["ciudad"], obs["mes"])]
    _, f5 = linaje.refs_posts(plata_m, "oro_observatorio_ciudad_mes", ["ciudad", "mes_clave"]); filas_lin.append(f5)
    _, f6 = linaje.refs_geo(plata_geo.rename(columns={"zona_metro": "ciudad"}).assign(zona_metro=plata_geo["zona_metro"]),
                            "oro_observatorio_ciudad_mes", ["ciudad", "mes"]); filas_lin.append(f6)

    # ---------------------------------------------------------------- 11. Linaje: tabla detalle + columnas resumen
    lin = linaje.tabla_linaje(filas_lin)
    lin.to_parquet(C.LINAJE / "linaje_oro.parquet", index=False)
    res = linaje.resumen_por_fila(lin)
    salidas = {"actividad_clima_ciudad_dia": dia, "actividad_clima_ciudad_semana": sem,
               "clima_municipal_mes": oro_mun.drop(columns="geometry"), "clima_metro_mes": oro_met,
               "observatorio_ciudad_mes": obs}
    for nombre, t in salidas.items():
        t = t.join(res, on="id_linaje")
        t["id_ejecucion"] = run_id
        if "n_posts" in t:
            t["baja_confianza"] = t["n_posts"] < C.UMBRAL_K_MIN          # celdas pequeñas: no publicar sin agregación
        t.to_parquet(C.ORO / f"{nombre}.parquet", index=False)
        salidas[nombre] = t
    problemas = linaje.verificar()
    assert not problemas, problemas
    log.info("Linaje: %d referencias Bronce para %d filas Oro en %d tablas | verificación OK",
             len(lin), sum(len(t) for t in salidas.values()), len(salidas))

    # ---------------------------------------------------------------- 12. Mapas
    for mes in ["2026-10", "2026-11"]:
        mapas.mapa_estatico(oro_mun, mes, C.RAIZ / "docs" / "E2" / "mapas" / f"anomalia_tmax_{mes}.png")
    mapas.mapa_interactivo(oro_mun, "2026-11", C.RAIZ / "docs" / "E2" / "mapas" / "clima_municipal_2026-11.html")

    reporte_rastreo.main()
    rho = dia[["temp_max_c", "lluvia_mm", "pct_posts_clima"]].corr(method="spearman")["pct_posts_clima"].round(3).to_dict()
    log.info("Oro: %s", {k: len(v) for k, v in salidas.items()})
    resumen["oro"] = {**{k: len(v) for k, v in salidas.items()}, "muestra_estratificada": len(muestra),
                      "spearman_pct_posts_clima": rho}
    resumen["reduccion"]["agregacion"] = f"{len(plata)} posts -> {len(dia)} filas ciudad-día"
    resumen["geo"] = {"municipios": int(plata_geo["shapeID"].nunique()), "puerta": rep_geo,
                      "celdas_compartidas": int(plata_geo["celda_compartida"].sum()),
                      "dist_max_celda_km": float(plata_geo["dist_celda_municipio_km"].max()),
                      "rango_intraurbano": {f"{z} {m_}": v for (z, m_), v in oro_met.set_index(["zona_metro", "mes"])["rango_termico_intraurbano_c"].items()}}
    resumen["linaje"] = {"referencias": len(lin), "filas_oro": sum(len(t) for t in salidas.values())}

    resumen["duracion_s"] = round(time.time() - t0, 2)
    with open(C.REPORTES / "resumen_ejecucion.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, default=lambda o: str(o))
    log.info("=== Fin OK en %.2f s ===", resumen["duracion_s"])
    return resumen


if __name__ == "__main__":
    ejecutar()
