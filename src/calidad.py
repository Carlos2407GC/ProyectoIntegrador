"""
Puerta de Calidad automática (Pandera).

- esquema_entrada: reglas estructurales y de rango que un registro integrado debe cumplir
  para poder limpiarse. Lo que falla va a CUARENTENA con su motivo; nada se borra en silencio.
- esquema_plata: contrato estricto de la capa Plata (tipos exactos, columnas cerradas,
  sin nulos en campos obligatorios). Si falla, el pipeline se detiene: es un error del
  propio pipeline, no de los datos.
"""
from datetime import datetime

import pandas as pd
import pandera.pandas as pa
from pandera.errors import SchemaErrors

from src import config as C

SUBS = list(C.SUBREDDITS)
CIUDADES = list(C.JERARQUIA_GEO)
VENTANA = (pd.Timestamp(C.FECHA_MIN), pd.Timestamp(C.FECHA_MAX) + pd.Timedelta(days=1))

esquema_entrada = pa.DataFrameSchema(
    {
        "post_id": pa.Column(str, nullable=False, unique=True,
                             checks=pa.Check.str_matches(r"^[0-9a-z]{5,10}$", error="formato de id de Reddit")),
        "subreddit": pa.Column(str, nullable=False,
                               checks=pa.Check.isin(SUBS, error="subreddit fuera del alcance del proyecto")),
        "ciudad": pa.Column(str, nullable=False, checks=pa.Check.isin(CIUDADES)),
        "creado_local": pa.Column("datetime64[ns]", nullable=False, checks=[
            pa.Check(lambda s: (s >= VENTANA[0]) & (s < VENTANA[1]), element_wise=False,
                     error=f"fecha fuera de la ventana {C.FECHA_MIN} a {C.FECHA_MAX}")]),
        "titulo": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=3)),
        "score": pa.Column(float, nullable=False, coerce=True,
                           checks=pa.Check.in_range(0, 100_000, error="score fuera de rango [0, 100000]")),
        "upvote_ratio": pa.Column(float, nullable=True, coerce=True,
                                  checks=pa.Check.in_range(0, 1, error="upvote_ratio fuera de [0, 1]")),
        "num_comentarios": pa.Column(float, nullable=True, coerce=True,
                                     checks=pa.Check.in_range(0, 50_000, error="num_comentarios fuera de rango [0, 50000]")),
    },
    strict=False, name="puerta_entrada",
)

esquema_plata = pa.DataFrameSchema(
    {
        "post_id": pa.Column(str, unique=True),
        "fuente": pa.Column(str, pa.Check.isin(["api", "legacy_csv"])),
        "fuentes_origen": pa.Column(str),
        "subreddit": pa.Column(str, pa.Check.isin(SUBS)),
        "ciudad": pa.Column(str, pa.Check.isin(CIUDADES)),
        "estado": pa.Column(str),
        "region": pa.Column(str, pa.Check.isin(["Occidente", "Centro", "Noreste"])),
        "autor_hash": pa.Column(str, nullable=True, checks=pa.Check.str_matches(r"^[0-9a-f]{64}$")),
        "creado_local": pa.Column("datetime64[ns]"),
        "fecha": pa.Column("datetime64[ns]"),
        "titulo": pa.Column(str),
        "texto": pa.Column(str, nullable=True),
        "texto_eliminado": pa.Column(bool),
        "flair": pa.Column(str, nullable=True),
        "score": pa.Column("int64", pa.Check.in_range(0, 100_000)),
        "upvote_ratio": pa.Column(float, pa.Check.in_range(0, 1)),
        "upvote_ratio_imputado": pa.Column(bool),
        "num_comentarios": pa.Column("int64", pa.Check.ge(0)),
        "num_comentarios_imputado": pa.Column(bool),
        "temp_max_c": pa.Column(float, pa.Check.in_range(-10, 50)),
        "temp_min_c": pa.Column(float, pa.Check.in_range(-15, 40)),
        "lluvia_mm": pa.Column(float, pa.Check.ge(0)),
        "viento_max_kmh": pa.Column(float, pa.Check.ge(0)),
        "es_tema_clima": pa.Column(bool),
        "longitud_titulo": pa.Column("int64", pa.Check.gt(0)),
        "atipico_iqr_score": pa.Column(bool),
        "atipico_z_robusto_comentarios": pa.Column(bool),
        "anomalia_iforest": pa.Column(bool),
        "score_winsor": pa.Column(float, pa.Check.ge(0)),
        "log_score_z": pa.Column(float),
        "log_comentarios_z": pa.Column(float),
        "longitud_titulo_minmax": pa.Column(float, pa.Check.in_range(0, 1)),
        "temp_max_minmax": pa.Column(float, pa.Check.in_range(0, 1)),
        "temp_max_suavizada": pa.Column(float),
        "franja_horaria": pa.Column(str, pa.Check.isin(["madrugada", "mañana", "tarde", "noche"])),
        "periodo_dia": pa.Column(str, pa.Check.isin(["día", "noche"])),
        "dia_semana": pa.Column(str),
        "tipo_dia": pa.Column(str, pa.Check.isin(["laboral", "fin de semana"])),
        "semana_iso": pa.Column("int64"),
        "mes": pa.Column(str),
        "nivel_temperatura": pa.Column(str, pa.Check.isin(["fresco", "templado", "caluroso", "muy caluroso"])),
        "nivel_lluvia": pa.Column(str, pa.Check.isin(["seco", "ligera", "moderada", "fuerte"])),
        "nivel_popularidad": pa.Column(str, pa.Check.isin(["baja", "media", "alta", "viral"])),
        # ---- linaje (E2)
        "bronce_archivo": pa.Column(str, pa.Check.str_startswith("data/bronze/")),
        "bronce_linea": pa.Column("int64", pa.Check.ge(1)),
        "bronce_refs": pa.Column(str, pa.Check.str_startswith("[")),
        "clima_bronce_archivo": pa.Column(str, pa.Check.str_startswith("data/bronze/")),
        "clima_bronce_posicion": pa.Column("int64", pa.Check.ge(0)),
        "fecha_ingesta": pa.Column(str, pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2}T")),
        "id_ejecucion": pa.Column(str),
        "respaldo_campo": pa.Column(str, nullable=True),
    },
    strict=True, coerce=False, name="contrato_plata",
)


def puerta_de_calidad(df: pd.DataFrame, esquema=esquema_entrada, etapa="entrada"):
    """Valida con Pandera en modo lazy. Devuelve (validos, cuarentena, reporte).

    Cada registro rechazado conserva todas sus columnas originales más:
    motivo_cuarentena (todas las reglas que violó), etapa y timestamp.
    """
    df = df.reset_index(drop=True)
    try:
        esquema.validate(df, lazy=True)
        fallos = pd.DataFrame(columns=["index", "column", "check", "failure_case"])
    except SchemaErrors as e:
        fallos = e.failure_cases.copy()
    fallos = fallos[fallos["index"].notna()].copy()
    fallos["index"] = fallos["index"].astype(int)
    fallos["motivo"] = (fallos["column"].map(str) + ": " + fallos["check"].map(str)
                        + " (valor=" + fallos["failure_case"].map(str) + ")")
    motivos = fallos.groupby("index")["motivo"].agg(lambda m: " ; ".join(sorted(set(m))))

    malos = df.index.isin(motivos.index)
    cuarentena = df[malos].copy()
    cuarentena["motivo_cuarentena"] = motivos.reindex(cuarentena.index).values
    cuarentena["etapa"] = etapa
    cuarentena["fecha_cuarentena"] = datetime.now().isoformat(timespec="seconds")
    validos = df[~malos].copy()

    reporte = {
        "etapa": etapa, "esquema": esquema.name, "entrada": int(len(df)),
        "validos": int(len(validos)), "cuarentena": int(len(cuarentena)),
        "conservacion_ok": int(len(validos) + len(cuarentena)) == int(len(df)),
        "fallos_por_regla": (fallos.assign(regla=fallos["column"].map(str) + " · " + fallos["check"].map(str))
                             .groupby("regla")["index"].nunique().sort_values(ascending=False).to_dict()),
    }
    return validos, cuarentena, reporte


def validar_contrato_plata(df: pd.DataFrame) -> pd.DataFrame:
    """Contrato estricto: si falla se lanza la excepción (no se escribe Plata).
    Las columnas categóricas (E3) se validan por sus valores."""
    d = df.copy()
    for c in d.columns:
        if isinstance(d[c].dtype, pd.CategoricalDtype):
            d[c] = d[c].astype(object).where(d[c].notna(), None)
    return esquema_plata.validate(d, lazy=True)
