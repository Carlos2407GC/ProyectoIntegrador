"""
Limpieza estadística: valores faltantes, atípicos y ruido.
"""
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import IsolationForest
from sklearn.impute import KNNImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from src import config as C


# ============================================================ 1. VALORES FALTANTES
def perfil_faltantes(df, columnas):
    return (df[columnas].isna().mean().mul(100).round(2).rename("% faltante").to_frame()
            .assign(n_faltantes=df[columnas].isna().sum()))


def diagnosticar_mecanismo(df, variable, predictores_num, predictores_cat=()):
    """Diagnóstico empírico del mecanismo de ausencia de `variable`.

    1) Prueba de Mann-Whitney por cada predictor numérico observado: ¿difiere su
       distribución entre filas con y sin el dato? (sin diferencias -> compatible con MCAR)
    2) Chi-cuadrada contra cada predictor categórico.
    3) Regresión logística del indicador de ausencia sobre los predictores; AUC cercano
       a 0.5 => la ausencia no es predecible con lo observado (MCAR); AUC alto => MAR.
    MNAR no se puede probar con los datos observados: se argumenta por conocimiento del dominio.
    """
    falta = df[variable].isna()
    pruebas = []
    for p in predictores_num:
        a, b = df.loc[falta, p].dropna(), df.loc[~falta, p].dropna()
        if len(a) > 5 and len(b) > 5:
            u = stats.mannwhitneyu(a, b)
            pruebas.append({"variable": variable, "predictor": p, "prueba": "Mann-Whitney",
                            "mediana_si_falta": round(a.median(), 3), "mediana_no_falta": round(b.median(), 3),
                            "p_valor": u.pvalue})
    for p in predictores_cat:
        tabla = pd.crosstab(df[p], falta)
        if tabla.shape[1] == 2:
            chi = stats.chi2_contingency(tabla)
            pruebas.append({"variable": variable, "predictor": p, "prueba": "Chi-cuadrada",
                            "mediana_si_falta": None, "mediana_no_falta": None, "p_valor": chi.pvalue})
    X = pd.get_dummies(df[list(predictores_num) + list(predictores_cat)], drop_first=True).astype(float)
    X = X.fillna(X.median())
    auc = np.nan
    if falta.sum() > 10:
        lr = LogisticRegression(max_iter=1000).fit(X, falta)
        auc = roc_auc_score(falta, lr.predict_proba(X)[:, 1])
    return pd.DataFrame(pruebas), auc


def imputar(df):
    """Imputación justificada por mecanismo (ver docs/E1/ENTREGA.md):

    - num_comentarios (MCAR, fallos aleatorios de la API): mediana del subreddit.
      Al ser MCAR la mediana no sesga y el grupo respeta la diferencia de actividad entre comunidades.
    - upvote_ratio (MAR, depende de score y fuente): KNN (k=7) sobre log(score) y log(comentarios),
      que son justamente las variables que explican la ausencia.
    - texto (MNAR, posts eliminados/removidos por su propio contenido): NO se imputa; se marca
      texto_eliminado=True. Inventar texto sesgaría cualquier análisis de sentimiento.
    """
    df = df.copy()
    df["num_comentarios_imputado"] = df["num_comentarios"].isna()
    med = df.groupby("subreddit")["num_comentarios"].transform("median")
    df["num_comentarios"] = df["num_comentarios"].fillna(med).round().astype("int64")

    df["upvote_ratio_imputado"] = df["upvote_ratio"].isna()
    X = pd.DataFrame({"log_score": np.log1p(df["score"]), "log_com": np.log1p(df["num_comentarios"]),
                      "ratio": df["upvote_ratio"]})
    df["upvote_ratio"] = KNNImputer(n_neighbors=7).fit_transform(X)[:, 2].round(2)

    df["texto_eliminado"] = df["texto"].isna() | df["texto"].isin(["[removed]", "[deleted]"])
    df.loc[df["texto_eliminado"], "texto"] = np.nan
    return df


# ============================================================ 2. ATÍPICOS
def atipicos_iqr(s, k=1.5):
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    return (s < q1 - k * iqr) | (s > q3 + k * iqr), (q1 - k * iqr, q3 + k * iqr)


def z_robusto(s):
    """Z-score robusto: (x - mediana) / (1.4826 * MAD). No se deja arrastrar por los propios atípicos."""
    mad = (s - s.median()).abs().median()
    return (s - s.median()) / (1.4826 * mad if mad else 1)


def tratar_atipicos(df, contaminacion=0.03):
    """Detección con tres métodos complementarios y tratamiento NO destructivo.

    - IQR sobre log1p(score): la distribución de votos es log-normal (cola pesada), así que el
      IQR se aplica en escala logarítmica para no marcar como atípico todo post popular.
    - Z robusto (MAD) sobre log1p(num_comentarios), umbral |z| > 3.5 (Iglewicz y Hoaglin).
    - Isolation Forest multivariado: detecta combinaciones raras (p. ej. muchos votos con ratio bajo).
    Tratamiento: los atípicos válidos (posts virales) se conservan y se marcan; para modelos
    se crea score_winsor (recorte a percentiles 1-99). Los valores imposibles ya se fueron a cuarentena.
    """
    df = df.copy()
    log_s = np.log1p(df["score"])
    df["atipico_iqr_score"], lim = atipicos_iqr(log_s)
    df["atipico_z_robusto_comentarios"] = z_robusto(np.log1p(df["num_comentarios"])).abs() > 3.5
    X = np.column_stack([log_s, np.log1p(df["num_comentarios"]), df["upvote_ratio"], df["longitud_titulo"]])
    iforest = IsolationForest(n_estimators=300, contamination=contaminacion, random_state=C.SEMILLA, n_jobs=-1)
    iforest.fit(X)
    # E3: antes fit_predict() + score_samples() puntuaban dos veces; predict == (score_samples < offset_)
    puntaje = iforest.score_samples(X)
    df["anomalia_iforest"] = puntaje < iforest.offset_
    df["iforest_puntaje"] = -puntaje
    p1, p99 = df["score"].quantile([0.01, 0.99])
    df["score_winsor"] = df["score"].clip(p1, p99).astype(float)
    limites = {"iqr_log_score": [round(float(np.expm1(lim[0])), 1), round(float(np.expm1(lim[1])), 1)],
               "winsor_p1_p99": [float(p1), float(p99)]}
    return df, limites


# ============================================================ 3. RUIDO
def suavizar_clima(clima, ventana=3):
    """Ruido en series de temperatura: media móvil centrada de 3 días por ciudad
    (suavizado por medias, Han y Kamber). Se conserva la serie original."""
    clima = clima.sort_values(["ciudad", "fecha"]).copy()
    clima["temp_max_suavizada"] = (clima.groupby("ciudad")["temp_max_c"]
                                   .transform(lambda s: s.rolling(ventana, center=True, min_periods=1).mean()).round(2))
    return clima
