"""Construye docs/E1/limpieza.ipynb (se ejecuta después con nbconvert)."""
import nbformat as nbf
from pathlib import Path

nb = nbf.v4.new_notebook()
M = lambda s: nbf.v4.new_markdown_cell(s.strip())
K = lambda s: nbf.v4.new_code_cell(s.strip())
cells = []

cells += [M("""
# E1 · Pipeline de limpieza y preprocesamiento (Bronce → Plata → Oro)
**Ingeniería de Datos (ATD-2602) · Grupo LCS2 · TecNM Instituto Tecnológico de Colima**

Este cuaderno documenta y ejecuta paso a paso el pipeline de `src/`. El orquestador de producción es
`python -m src.pipeline`; aquí se usan las mismas funciones para mostrar evidencia y justificar cada decisión.

| Fuente | Formato | Contenido | Problemas típicos |
|---|---|---|---|
| A · API de Reddit | JSONL anidado `{kind, data}` | posts 20-oct → 30-nov | epoch UTC, `[removed]`, fallos de captura |
| B · Export legacy | CSV con columnas en español | posts 1-oct → 10-nov | fechas texto local, `"1.2k"`, `"93%"`, ciudades en texto libre |
| C · Open-Meteo (real) | JSON por ciudad | clima diario de 4 ciudades | series con ruido diario |

> **Nota:** las fuentes A y B son simuladas con `src/simulacion/generar_bronze_reddit.py` (la API de Reddit exige aprobación previa desde nov-2025); la fuente C es real, descargada del archivo histórico de Open-Meteo.
"""),
K("""
import sys, json, warnings
from pathlib import Path
RAIZ = Path.cwd().resolve()
while not (RAIZ / "src").exists(): RAIZ = RAIZ.parent
sys.path.insert(0, str(RAIZ)); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from src import config as C, integracion as I, calidad as Q, limpieza as L, transformacion as T
pd.set_option("display.max_columns", 30); pd.set_option("display.width", 160)
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False})
"""),
M("## 1. Ingesta de la capa Bronce"),
K("""
api, legacy, clima = I.leer_api(), I.leer_legacy(), I.leer_clima()
print(f"API: {api.shape} | legacy: {legacy.shape} | clima: {clima.shape}")
pd.read_csv(RAIZ / "data/bronze/reddit/reddit_export_legacy.csv", dtype=str).head(4)
"""),
M("""
## 2. Integración y resolución de conflictos
Discrepancias resueltas al llevar ambas fuentes al **esquema canónico**:

| Conflicto | Fuente A (API) | Fuente B (CSV) | Resolución |
|---|---|---|---|
| Nombres de columna | inglés (`score`, `num_comments`) | español (`Votos`, `Comentarios`) | mapeo explícito a esquema canónico |
| Fecha | epoch UTC (float) | `dd/mm/aaaa HH:MM` local | ambas a `datetime64` hora de México; fechas imposibles → NaT → cuarentena |
| Votos | entero | texto `"1.2k"`, `"N/D"` | `votos_a_int` (k → ×1000, texto no numérico → NaN) |
| Ratio | fracción 0-1 | `"93%"` | `porcentaje_a_fraccion` |
| Subreddit | `mexicocity` | `r/MexicoCity`, `r/mexicocity` | quitar prefijo y minúsculas |
| Ciudad | derivada del subreddit | texto libre (`CDMX`, `Cd. de México`, `DF`) | diccionario canónico; si choca con el subreddit, gana el subreddit |
| Autor (PII) | usuario | usuario | SHA-256 + salt (Sesión 52) |
| Duplicados | mismo post en A y B con votos distintos | | gana API y la captura más reciente; *coalesce* para campos vacíos |
"""),
K("""
posts, conflictos = I.integrar(api, legacy)
print("Posts únicos:", len(posts), "| en ambas fuentes:", (posts.fuentes_origen == "api+legacy_csv").sum())
print("Conflictos de valor por campo:"); print(conflictos.campo.value_counts().to_string())
conflictos.head(5)
"""),
K("""
clima = L.suavizar_clima(clima)
posts = I.unir_clima(posts, clima)
posts[["post_id", "fuente", "fuentes_origen", "ciudad", "creado_local", "score", "upvote_ratio", "temp_max_c", "lluvia_mm"]].head()
"""),
M("""
## 3. Puerta de Calidad automática (Pandera) y cuarentena
Antes de limpiar, cada registro integrado pasa por `esquema_entrada` (formato de id, subreddit dentro del
alcance, fecha dentro de la ventana, `score ∈ [0, 100000]`, `upvote_ratio ∈ [0,1]`, `num_comentarios ∈ [0, 50000]`, campos obligatorios no nulos).
La validación es *lazy*: se acumulan **todas** las reglas que viola cada fila. Lo que falla se escribe en
`data/cuarentena/` con su motivo; se verifica que `válidos + cuarentena = entrada` (nada se borra en silencio).
"""),
K("""
validos, cuarentena, rep = Q.puerta_de_calidad(posts)
print(json.dumps({k: rep[k] for k in ["entrada", "validos", "cuarentena", "conservacion_ok"]}, indent=1))
pd.Series(rep["fallos_por_regla"]).rename("registros").to_frame()
"""),
K("""
cuarentena[["post_id", "fuente", "subreddit", "creado_local", "score", "upvote_ratio", "num_comentarios", "motivo_cuarentena"]].head(10)
"""),
M("""
## 4. Valores faltantes: diagnóstico del mecanismo e imputación
Para cada variable se compara la distribución de las demás entre filas *con* y *sin* el dato (Mann-Whitney /
Chi-cuadrada) y se ajusta una regresión logística del indicador de ausencia (AUC ≈ 0.5 → no predecible → MCAR).
MNAR no es comprobable con datos observados: se decide por conocimiento del dominio.
"""),
K("""
df = validos.copy()
df["post_id"] = df["post_id"].astype(str)
df["longitud_titulo"] = df["titulo"].str.len().astype("int64")
df["es_tema_clima"] = df["titulo"].str.lower().str.contains(C.REGEX_CLIMA, regex=True)
df["log_score"] = np.log1p(df["score"])
df.loc[df["texto"].isin(["[removed]", "[deleted]"]), "texto"] = np.nan
perfil = L.perfil_faltantes(df, ["upvote_ratio", "num_comentarios", "texto", "autor_hash", "flair"])
ax = perfil["% faltante"].sort_values().plot.barh(color="#64748b", figsize=(6, 2.6), title="% de valores faltantes (tras la puerta)")
ax.bar_label(ax.containers[0], fmt="%.1f%%", fontsize=8); plt.show(); perfil
"""),
K("""
resultados = {}
for var, sub, num, cat in [("num_comentarios", df.fuente == "api", ["log_score", "upvote_ratio", "longitud_titulo"], ["ciudad"]),
                           ("upvote_ratio", df.index == df.index, ["log_score", "longitud_titulo"], ["fuente"]),
                           ("texto", df.index == df.index, ["log_score", "upvote_ratio", "longitud_titulo"], ["fuente"])]:
    pruebas, auc = L.diagnosticar_mecanismo(df[sub], var, num, cat)
    resultados[var] = auc
    print(f"\\n### {var}  ·  AUC del indicador de ausencia = {auc:.3f}")
    print(pruebas.round(4).to_string(index=False))
"""),
K("""
fig, ax = plt.subplots(1, 2, figsize=(10, 3.2))
m = df.upvote_ratio.isna()
ax[0].hist([df.loc[~m, "log_score"], df.loc[m, "log_score"]], bins=30, density=True, label=["ratio observado", "ratio faltante"], color=["#94a3b8", "#dc2626"])
ax[0].set_title("upvote_ratio: la ausencia depende del score (MAR)"); ax[0].set_xlabel("log(1+score)"); ax[0].legend(fontsize=8)
m2 = df.num_comentarios.isna() & (df.fuente == "api")
ax[1].hist([df.loc[(df.fuente == "api") & ~m2, "log_score"], df.loc[m2, "log_score"]], bins=30, density=True, label=["observado", "faltante"], color=["#94a3b8", "#2563eb"])
ax[1].set_title("num_comentarios (API): sin relación (MCAR)"); ax[1].set_xlabel("log(1+score)"); ax[1].legend(fontsize=8)
plt.tight_layout(); plt.show()
"""),
M("""
**Diagnóstico e imputación elegida**

| Variable | Evidencia | Mecanismo | Tratamiento |
|---|---|---|---|
| `num_comentarios` | Dentro de la API ninguna variable observada explica la ausencia (p > 0.2; AUC ≈ 0.57). Solo falla la API. | **MCAR** (dentro de la fuente) | Mediana del subreddit; bandera `num_comentarios_imputado` |
| `upvote_ratio` | Falta casi solo en posts con pocos votos del CSV legacy (p < 0.001; AUC ≈ 0.98) | **MAR** (depende de `score` y `fuente`, observados) | KNN (k = 7) sobre log(score) y log(comentarios); bandera |
| `texto` | No lo explica ninguna variable observada, pero la causa es el propio contenido: moderación (`[removed]`) o autor borrado | **MNAR** (por dominio) | **No se imputa**; `texto_eliminado = True` |
| `autor_hash` | Cuentas `[deleted]` | Estructural | Se deja nulo (es PII, no se inventa) |
| `flair` | Opcional en Reddit | Estructural, no es error | Se deja nulo |
"""),
K("""
df = L.imputar(df.drop(columns="log_score"))
df[["num_comentarios_imputado", "upvote_ratio_imputado", "texto_eliminado"]].sum().rename("filas").to_frame()
"""),
M("""
## 5. Atípicos y ruido
Los valores **imposibles** (score 999999, ratio 1.7, comentarios negativos) ya se fueron a cuarentena: son errores, no atípicos.
Lo que queda es variación real con cola pesada (posts virales). Se comparan tres detectores y se **marcan sin borrar**.
"""),
K("""
df, limites = L.tratar_atipicos(df)
print("Límites:", limites)
print(df[["atipico_iqr_score", "atipico_z_robusto_comentarios", "anomalia_iforest"]].sum().to_string())
fig, ax = plt.subplots(1, 3, figsize=(13, 3.3))
ax[0].hist(df.score, bins=60, color="#94a3b8"); ax[0].set_title("score crudo: cola pesada"); ax[0].set_yscale("log")
ax[1].hist(np.log1p(df.score), bins=40, color="#64748b")
lo, hi = np.log1p(limites["iqr_log_score"]); [ax[1].axvline(v, c="#dc2626", ls="--") for v in (lo, hi)]
ax[1].set_title("log(1+score) y límites IQR")
c = np.where(df.anomalia_iforest, "#dc2626", "#94a3b8")
ax[2].scatter(np.log1p(df.score), df.upvote_ratio, s=6, c=c); ax[2].set_xlabel("log(1+score)"); ax[2].set_ylabel("upvote_ratio")
ax[2].set_title("Isolation Forest (rojo = anomalía)")
plt.tight_layout(); plt.show()
"""),
K("""
pd.crosstab(df.atipico_iqr_score, df.anomalia_iforest, margins=True, rownames=["IQR"], colnames=["IForest"])
"""),
K("""
# Ruido: texto (limpieza en la integración) y serie de temperatura (suavizado por media móvil)
ej = clima[clima.ciudad == "Monterrey"].sort_values("fecha")
plt.figure(figsize=(10, 2.8)); plt.plot(ej.fecha, ej.temp_max_c, c="#cbd5e1", label="original")
plt.plot(ej.fecha, ej.temp_max_suavizada, c="#0f766e", label="media móvil 3 días"); plt.legend(); plt.title("Monterrey: temperatura máxima"); plt.show()
print(I.limpiar_texto("  TORMENTA FUERTE AHORITA EN GUADALAJARA &amp; SIN LUZ   https://x.com/a  "))
"""),
M("## 6. Normalización y estandarización"),
K("""
df = T.normalizar(df)
fig, ax = plt.subplots(1, 4, figsize=(14, 2.8))
for a, (c, t) in zip(ax, [("longitud_titulo", "original"), ("longitud_titulo_minmax", "Min-Max [0,1]"),
                          ("num_comentarios", "original"), ("log_comentarios_z", "Z-score de log1p")]):
    a.hist(df[c], bins=35, color="#475569"); a.set_title(f"{c}\\n{t}", fontsize=9)
plt.tight_layout(); plt.show()
df[["longitud_titulo_minmax", "temp_max_minmax", "log_score_z", "log_comentarios_z"]].describe().loc[["mean", "std", "min", "max"]].round(3)
"""),
M("""
## 7. Discretización y jerarquías conceptuales

| Dimensión | Nivel 1 | Nivel 2 | Nivel 3 |
|---|---|---|---|
| Tiempo (hora) | `creado_local` | `franja_horaria` (madrugada/mañana/tarde/noche) | `periodo_dia` (día/noche) |
| Tiempo (calendario) | `fecha` | `dia_semana` → `tipo_dia` | `semana_iso` → `mes` |
| Geografía | `ciudad` | `estado` | `region` (Occidente/Centro/Noreste) |
| Clima | `temp_max_c` | `nivel_temperatura` (umbrales de confort 22/28/32 °C) | |
| Clima | `lluvia_mm` | `nivel_lluvia` (0.5/5/20 mm) | |
| Popularidad | `score` | `nivel_popularidad` (cuantiles 50/85/98 %) | |
"""),
K("""
df = T.discretizar(df)
fig, ax = plt.subplots(1, 3, figsize=(13, 3))
df.nivel_temperatura.value_counts().reindex(["fresco", "templado", "caluroso", "muy caluroso"]).plot.bar(ax=ax[0], color="#f59e0b", title="nivel_temperatura")
df.groupby(["region", "ciudad"]).size().plot.barh(ax=ax[1], color="#64748b", title="ciudad → región")
df.nivel_popularidad.value_counts().reindex(["baja", "media", "alta", "viral"]).plot.bar(ax=ax[2], color="#2563eb", title="nivel_popularidad")
for a in ax: a.tick_params(labelsize=8)
plt.tight_layout(); plt.show()
"""),
M("""
## 8. Reducción de datos
Tres estrategias: **selección de variables** por filtro (varianza y correlación de Spearman), **muestreo estratificado**
por ciudad para análisis exploratorio y **agregación** ciudad-día / ciudad-semana para la capa Oro.
"""),
K("""
num = ["score", "score_winsor", "num_comentarios", "upvote_ratio", "longitud_titulo", "temp_max_c", "temp_min_c",
       "temp_max_suavizada", "lluvia_mm", "viento_max_kmh"]
sel = T.seleccionar_variables(df[num]); print(sel)
corr = df[num].corr(method="spearman")
plt.figure(figsize=(6.5, 5)); plt.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1); plt.colorbar(shrink=.8)
plt.xticks(range(len(num)), num, rotation=60, ha="right", fontsize=8); plt.yticks(range(len(num)), num, fontsize=8)
plt.title("Correlación de Spearman"); plt.tight_layout(); plt.show()
"""),
M("""
**Decisión:** para modelado se usa `score_winsor` en lugar de `score` (ρ = 1, más robusto), se conserva solo una de
`score`/`num_comentarios` en modelos lineales (ρ ≈ 0.91) y `temp_max_suavizada` reemplaza a `temp_max_c`. Plata conserva
todas las columnas (trazabilidad); la reducción se aplica en Oro y en los conjuntos de modelado.
"""),
K("""
df["score"] = df["score"].astype("int64")
df["fecha_ingesta"] = df["bronce_archivo"].map(lambda a: C.FUENTES_BRONCE[a]["fecha_ingesta"])  # linaje (E2)
df["id_ejecucion"] = "cuaderno"
for c in ["bronce_linea", "clima_bronce_posicion"]: df[c] = df[c].astype("int64")
for c in ["autor_hash", "texto", "flair"]:
    df[c] = df[c].astype(object).where(df[c].notna(), None)
plata = df[list(Q.esquema_plata.columns)].sort_values("creado_local").reset_index(drop=True)
Q.validar_contrato_plata(plata)          # contrato estricto: tipos, columnas cerradas y rangos
muestra = T.muestra_estratificada(plata)
dia, sem = T.agregar_oro(plata)
pd.DataFrame({"Plata (posts)": plata.ciudad.value_counts(normalize=True), "Muestra 30 %": muestra.ciudad.value_counts(normalize=True)}).round(3)
"""),
K("""
print(f"Reducción por agregación: {len(plata)} posts -> {len(dia)} filas ciudad-día ({100*len(dia)/len(plata):.1f} %)")
fig, ax = plt.subplots(1, 2, figsize=(11, 3.4))
for ciudad, g in dia.groupby("ciudad"):
    ax[0].scatter(g.lluvia_mm, g.pct_posts_clima, s=12, label=ciudad)
ax[0].set_xlabel("lluvia del día (mm)"); ax[0].set_ylabel("% posts sobre clima"); ax[0].legend(fontsize=7)
ax[0].set_title("Oro: conversación vs lluvia (ciudad-día)")
for ciudad, g in sem.groupby("ciudad"):
    ax[1].plot(g.semana_inicio, g.pct_posts_clima, marker="o", ms=3, label=ciudad)
ax[1].set_title("Oro: % posts sobre clima por semana"); ax[1].tick_params(axis="x", labelsize=7, rotation=30)
plt.tight_layout(); plt.show()
dia[["temp_max_c", "lluvia_mm", "pct_posts_clima"]].corr(method="spearman").round(3)
"""),
M("""
## 9. Conclusiones
* Las tres fuentes quedaron en un esquema único; los conflictos de valor entre fuentes se resolvieron con una regla explícita y se documentan en `docs/E1/reportes/conflictos_integracion.csv`.
* La Puerta de Calidad envió a cuarentena los registros inválidos con su motivo y comprueba que no se pierda ninguno.
* Cada imputación está ligada al mecanismo diagnosticado; los posts virales se conservan como atípicos legítimos.
* La capa Oro reduce los posts a una tabla ciudad-día con clima real, lista para el análisis de la siguiente entrega.
"""),
]
nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
Path("docs/E1").mkdir(parents=True, exist_ok=True)
nbf.write(nb, "docs/E1/limpieza.ipynb")
print("ok")
