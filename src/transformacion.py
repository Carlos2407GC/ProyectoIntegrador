"""
Normalización, discretización con jerarquías conceptuales y reducción de datos.
"""
import numpy as np
import pandas as pd

from src import config as C

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = {10: "2026-10 octubre", 11: "2026-11 noviembre"}


# ============================================================ NORMALIZACIÓN / ESTANDARIZACIÓN
def min_max(s):
    rango = s.max() - s.min()
    return (s - s.min()) / rango if rango else s * 0


def z_score(s):
    return (s - s.mean()) / s.std(ddof=0)


def normalizar(df):
    """Min-Max para variables acotadas que se comparan en una escala 0-1 (longitud de título,
    temperatura); Z-score sobre log1p para conteos con cola pesada (score, comentarios), que
    después alimentan modelos sensibles a la escala (distancias, regresión)."""
    df = df.copy()
    df["longitud_titulo_minmax"] = min_max(df["longitud_titulo"]).round(4)
    df["temp_max_minmax"] = min_max(df["temp_max_c"]).round(4)
    df["log_score_z"] = z_score(np.log1p(df["score"])).round(4)
    df["log_comentarios_z"] = z_score(np.log1p(df["num_comentarios"])).round(4)
    return df


# ============================================================ DISCRETIZACIÓN + JERARQUÍAS
def discretizar(df):
    """Jerarquías conceptuales (nivel bajo -> alto):
    tiempo:      creado_local -> hora -> franja_horaria -> periodo_dia
                 fecha -> dia_semana -> tipo_dia ;  fecha -> semana_iso -> mes
    geografía:   ciudad -> estado -> region
    clima:       temp_max_c -> nivel_temperatura (umbrales de confort) ; lluvia_mm -> nivel_lluvia
    popularidad: score -> nivel_popularidad (cuantiles 50/85/98 = discretización por frecuencia)
    """
    df = df.copy()
    h = df["creado_local"].dt.hour
    df["franja_horaria"] = pd.cut(h, [-1, 5, 11, 18, 23], labels=["madrugada", "mañana", "tarde", "noche"]).astype(str)
    df["periodo_dia"] = np.where(df["franja_horaria"].isin(["mañana", "tarde"]), "día", "noche")
    dow = df["fecha"].dt.dayofweek
    df["dia_semana"] = dow.map(dict(enumerate(DIAS)))
    df["tipo_dia"] = np.where(dow >= 5, "fin de semana", "laboral")
    df["semana_iso"] = df["fecha"].dt.isocalendar().week.astype("int64")
    df["mes"] = df["fecha"].dt.month.map(MESES)
    df["estado"] = df["ciudad"].map(lambda c: C.JERARQUIA_GEO[c][0])
    df["region"] = df["ciudad"].map(lambda c: C.JERARQUIA_GEO[c][1])
    df["nivel_temperatura"] = pd.cut(df["temp_max_c"], [-np.inf, 22, 28, 32, np.inf],
                                     labels=["fresco", "templado", "caluroso", "muy caluroso"], right=False).astype(str)
    df["nivel_lluvia"] = pd.cut(df["lluvia_mm"], [-np.inf, 0.5, 5, 20, np.inf],
                                labels=["seco", "ligera", "moderada", "fuerte"], right=False).astype(str)
    q = df["score"].quantile([0.5, 0.85, 0.98]).tolist()
    df["nivel_popularidad"] = pd.cut(df["score"], [-np.inf] + q + [np.inf],
                                     labels=["baja", "media", "alta", "viral"]).astype(str)
    return df


# ============================================================ REDUCCIÓN
def seleccionar_variables(df, umbral_corr=0.9, umbral_var=1e-3):
    """Selección por filtro: descarta numéricas casi constantes y una de cada par muy correlacionado."""
    num = df.select_dtypes("number")
    baja_var = [c for c in num if num[c].var() < umbral_var]
    corr = num.drop(columns=baja_var).corr(method="spearman").abs()
    sup = corr.where(np.triu(np.ones(corr.shape, bool), 1))
    pares = [(a, b, round(sup.loc[a, b], 3)) for a in sup.index for b in sup.columns
             if pd.notna(sup.loc[a, b]) and sup.loc[a, b] > umbral_corr]
    return {"baja_varianza": baja_var, "pares_correlacionados": pares}


def muestra_estratificada(df, frac=0.3, por="ciudad"):
    """Muestreo estratificado sin reemplazo: conserva la proporción de cada ciudad (para EDA rápida)."""
    return df.groupby(por, group_keys=False).sample(frac=frac, random_state=C.SEMILLA)


def agregar_oro(plata):
    """Capa Oro: agregación ciudad-día y ciudad-semana (reducción por agregación)."""
    g = plata.groupby(["region", "estado", "ciudad", "fecha"])
    dia = g.agg(n_posts=("post_id", "count"), posts_clima=("es_tema_clima", "sum"),
                score_mediano=("score", "median"), comentarios_total=("num_comentarios", "sum"),
                ratio_medio=("upvote_ratio", "mean"), temp_max_c=("temp_max_c", "first"),
                temp_max_suavizada=("temp_max_suavizada", "first"), lluvia_mm=("lluvia_mm", "first"),
                nivel_temperatura=("nivel_temperatura", "first"), nivel_lluvia=("nivel_lluvia", "first")).reset_index()
    dia["pct_posts_clima"] = (100 * dia["posts_clima"] / dia["n_posts"]).round(1)
    dia["ratio_medio"] = dia["ratio_medio"].round(3)

    plata = plata.assign(semana_inicio=plata["fecha"] - pd.to_timedelta(plata["fecha"].dt.dayofweek, unit="D"))
    sem = (plata.groupby(["region", "ciudad", "semana_iso", "semana_inicio"])
           .agg(n_posts=("post_id", "count"), posts_clima=("es_tema_clima", "sum"),
                score_mediano=("score", "median"), temp_max_media=("temp_max_c", "mean"),
                lluvia_total_mm=("lluvia_mm", lambda s: s.groupby(plata.loc[s.index, "fecha"]).first().sum()))
           .reset_index())
    sem["pct_posts_clima"] = (100 * sem["posts_clima"] / sem["n_posts"]).round(1)
    sem["temp_max_media"] = sem["temp_max_media"].round(2)
    return dia, sem
