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

from src import calidad, config as C, integracion, limpieza, transformacion

for d in (C.PLATA, C.ORO, C.CUARENTENA, C.REPORTES):
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                    handlers=[logging.FileHandler(C.REPORTES / "ejecucion_pipeline.log", mode="w", encoding="utf-8"),
                              logging.StreamHandler()])
log = logging.getLogger("e1")

COLUMNAS_PLATA = list(calidad.esquema_plata.columns)


def ejecutar():
    t0 = time.time()
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    resumen = {"run_id": run_id}
    log.info("=== Pipeline E1 | run %s ===", run_id)

    # ---------------------------------------------------------------- 1. Ingesta Bronce
    api, legacy, clima = integracion.leer_api(), integracion.leer_legacy(), integracion.leer_clima()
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
    resumen["integracion"] = {"posts_unicos": len(posts),
                              "en_ambas_fuentes": int((posts["fuentes_origen"] == "api+legacy_csv").sum()),
                              "conflictos_valor": len(conflictos),
                              "conflictos_por_campo": conflictos["campo"].value_counts().to_dict() if len(conflictos) else {},
                              "ciudad_texto_vs_subreddit": n_conf_ciudad}

    # ---------------------------------------------------------------- 3. Puerta de Calidad
    validos, cuarentena, rep = calidad.puerta_de_calidad(posts)
    archivo_q = C.CUARENTENA / f"cuarentena_{run_id}.csv"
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
    for c in ["autor_hash", "texto", "flair"]:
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
    plata.to_parquet(C.PLATA / "posts_clima_plata.parquet", index=False)
    log.info("Plata: %d filas x %d columnas -> posts_clima_plata.parquet (contrato estricto OK)", *plata.shape)
    resumen["plata"] = {"filas": len(plata), "columnas": plata.shape[1]}

    # ---------------------------------------------------------------- 9. Oro
    dia, sem = transformacion.agregar_oro(plata)
    dia.to_parquet(C.ORO / "actividad_clima_ciudad_dia.parquet", index=False)
    sem.to_parquet(C.ORO / "actividad_clima_ciudad_semana.parquet", index=False)
    muestra = transformacion.muestra_estratificada(plata)
    muestra.to_parquet(C.PLATA / "muestra_estratificada_30pct.parquet", index=False)
    rho = dia[["temp_max_c", "lluvia_mm", "pct_posts_clima"]].corr(method="spearman")["pct_posts_clima"].round(3).to_dict()
    log.info("Oro: %d filas ciudad-día | %d ciudad-semana | reducción %d posts -> %d filas (%.1f%%)",
             len(dia), len(sem), len(plata), len(dia), 100 * len(dia) / len(plata))
    log.info("Muestra estratificada: %d filas (30%% por ciudad)", len(muestra))
    resumen["oro"] = {"ciudad_dia": len(dia), "ciudad_semana": len(sem), "muestra_estratificada": len(muestra),
                      "spearman_pct_posts_clima": rho}
    resumen["reduccion"]["agregacion"] = f"{len(plata)} posts -> {len(dia)} filas ciudad-día"

    resumen["duracion_s"] = round(time.time() - t0, 2)
    with open(C.REPORTES / "resumen_ejecucion.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, default=str)
    log.info("=== Fin OK en %.2f s ===", resumen["duracion_s"])
    return resumen


if __name__ == "__main__":
    ejecutar()
