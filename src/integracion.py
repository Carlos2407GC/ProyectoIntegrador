"""
Integración de fuentes heterogéneas y resolución de conflictos de esquema, tipos y valores.

Fuente A (API JSONL) + Fuente B (CSV legacy)  ->  esquema canónico de posts
Fuente C (Open-Meteo JSON por ciudad)         ->  tabla clima ciudad-día
"""
import glob
import hashlib
import html
import json
import os
import re
import unicodedata

import numpy as np
import pandas as pd

from src import config as C

LINEAS_INVALIDAS = []      # líneas de Bronce que no se pueden parsear (van a cuarentena con su motivo)

COLUMNAS = ["post_id", "fuente", "capturado_en", "subreddit", "ciudad", "autor_hash", "creado_local",
            "titulo", "texto", "score", "upvote_ratio", "num_comentarios", "flair"]


def _rel(ruta) -> str:
    """Ruta relativa a la raíz del repo (identificador estable del archivo Bronce)."""
    from pathlib import Path
    return Path(ruta).resolve().relative_to(C.RAIZ).as_posix()


def _sin_acentos(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def _salt() -> str:
    """Lee el salt desde el entorno o .env (nunca desde el código)."""
    env = C.RAIZ / ".env"
    if C.SALT_ENV not in os.environ and env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            if linea.startswith(C.SALT_ENV + "="):
                os.environ[C.SALT_ENV] = linea.split("=", 1)[1].strip()
    salt = os.environ.get(C.SALT_ENV, "")
    if len(salt) < 16:                                   # E3: falla cerrada (antes se aceptaba un salt vacío)
        raise RuntimeError(f"{C.SALT_ENV} ausente o débil (< 16 caracteres). Defínalo en .env; no se seudonimiza sin salt.")
    return salt


def seudonimizar_serie(autores: pd.Series) -> pd.Series:
    """SHA-256 + salt del nombre de usuario (PII). Cuentas borradas -> NaN.
    E3: el salt se lee una sola vez y se hashea cada usuario distinto una sola vez."""
    salt = _salt()
    validos = autores.dropna()
    validos = validos[~validos.isin(["[deleted]", ""])]
    unicos = {a: hashlib.sha256((salt + str(a).strip().lower()).encode()).hexdigest() for a in validos.unique()}
    return autores.map(unicos)


def seudonimizar(autor):
    return seudonimizar_serie(pd.Series([autor])).iloc[0]


# ------------------------------------------------------------------ conversores de tipo
def votos_a_int(v):
    """'1.2k' -> 1200, '345' -> 345, 'N/D' / '' -> NaN."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan
    s = str(v).strip().lower().replace(",", "")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)(k?)", s)
    if not m:
        return np.nan
    return float(m.group(1)) * (1000 if m.group(2) else 1)


def porcentaje_a_fraccion(v):
    """'93%' -> 0.93 ; '' -> NaN."""
    if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == "":
        return np.nan
    return float(str(v).strip().rstrip("%")) / 100


def normalizar_subreddit(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return np.nan
    return re.sub(r"^/?r/", "", str(s).strip()).lower()


def normalizar_ciudad(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return np.nan
    clave = _sin_acentos(str(s).strip().lower())
    return C.CIUDAD_CANON.get(clave, np.nan)


def limpiar_texto(s):
    """Ruido textual: entidades HTML, URLs, espacios repetidos y mayúsculas sostenidas."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return s
    s = html.unescape(str(s))
    s = re.sub(r"https?://\S+", "<URL>", s)
    s = re.sub(r"\s+", " ", s).strip()
    if s.isupper() and len(s) > 10:
        s = s.capitalize()
    return s


# ------------------------------------------------------------------ lectores por fuente
def leer_api(ruta=None) -> pd.DataFrame:
    ruta = ruta or C.BRONZE / "reddit" / "reddit_api_posts.jsonl"
    filas = []
    rel = _rel(ruta)
    with open(ruta, encoding="utf-8") as f:
        for n_linea, linea in enumerate(f, start=1):
            try:                                          # E3: una línea corrupta ya no detiene el pipeline
                r = json.loads(linea)
                d = r["data"]
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                LINEAS_INVALIDAS.append({"bronce_archivo": rel, "bronce_linea": n_linea, "fuente": "api",
                                         "motivo_cuarentena": f"línea Bronce ilegible: {type(e).__name__}",
                                         "contenido": linea[:300]})
                continue
            filas.append({
                "bronce_archivo": rel, "bronce_linea": n_linea,
                "post_id": d.get("id"), "fuente": "api", "capturado_en": r.get("_capturado_en"),
                "subreddit": d.get("subreddit"), "autor": d.get("author"),
                "creado_utc": d.get("created_utc"), "titulo": d.get("title"), "texto": d.get("selftext"),
                "score": d.get("score"), "upvote_ratio": d.get("upvote_ratio"),
                "num_comentarios": d.get("num_comments"), "flair": d.get("link_flair_text"),
            })
    df = pd.DataFrame(filas)
    # epoch UTC -> hora local de México
    df["creado_local"] = (pd.to_datetime(df["creado_utc"], unit="s", utc=True)
                          .dt.tz_convert(C.TZ).dt.tz_localize(None))
    df["subreddit"] = df["subreddit"].map(normalizar_subreddit)
    df["ciudad"] = df["subreddit"].map(C.SUBREDDITS)                 # ciudad derivada del subreddit
    df["capturado_en"] = pd.to_datetime(df["capturado_en"], utc=True, format="ISO8601").dt.tz_convert(C.TZ).dt.tz_localize(None)
    return df


def leer_legacy(ruta=None) -> pd.DataFrame:
    ruta = ruta or C.BRONZE / "reddit" / "reddit_export_legacy.csv"
    import csv as _csv
    with open(ruta, encoding="utf-8", newline="") as f:      # E3: filas con número de campos incorrecto -> cuarentena
        filas = list(_csv.reader(f))
    enc, cuerpo = filas[0], filas[1:]
    buenas, idx = [], []
    for i, fila in enumerate(cuerpo):
        if len(fila) == len(enc):
            buenas.append(fila); idx.append(i)
        else:
            LINEAS_INVALIDAS.append({"bronce_archivo": _rel(ruta), "bronce_linea": i + 2, "fuente": "legacy_csv",
                                     "motivo_cuarentena": f"fila CSV con {len(fila)} campos (se esperaban {len(enc)})",
                                     "contenido": ",".join(fila)[:300]})
    raw = pd.DataFrame(buenas, columns=enc, index=idx)
    df = pd.DataFrame({
        "bronce_archivo": _rel(ruta), "bronce_linea": raw.index + 2,      # +1 encabezado, +1 base 1
        "post_id": raw["ID_Post"].replace("", np.nan), "fuente": "legacy_csv",
        "subreddit": raw["Comunidad"].map(normalizar_subreddit), "autor": raw["Usuario"],
        # fecha en texto local dd/mm/aaaa; las fechas imposibles quedan NaT (se documentan en cuarentena)
        "creado_local": pd.to_datetime(raw["Fecha"], format="%d/%m/%Y %H:%M", errors="coerce"),
        "fecha_texto_original": raw["Fecha"],
        "titulo": raw["Titulo"], "texto": raw["Texto"].replace("", np.nan),
        "score": raw["Votos"].map(votos_a_int), "votos_texto_original": raw["Votos"],
        "upvote_ratio": raw["Ratio"].map(porcentaje_a_fraccion),
        "num_comentarios": pd.to_numeric(raw["Comentarios"], errors="coerce"),
        "flair": raw["Etiqueta"].replace("", np.nan),
        "ciudad_texto": raw["Ciudad"],
    })
    df["ciudad"] = df["ciudad_texto"].map(normalizar_ciudad)
    # conflicto subreddit vs ciudad capturada: manda el subreddit (dato del sistema, no captura manual)
    ciudad_sub = df["subreddit"].map(C.SUBREDDITS)
    df["conflicto_ciudad"] = ciudad_sub.notna() & df["ciudad"].notna() & (ciudad_sub != df["ciudad"])
    df["ciudad"] = ciudad_sub.fillna(df["ciudad"])
    df["capturado_en"] = pd.Timestamp("2026-11-12 00:00")              # fecha del export (metadato de la fuente)
    return df


def leer_clima(carpeta=None) -> pd.DataFrame:
    carpeta = carpeta or C.BRONZE / "clima"
    nombres = {"colima": "Colima", "guadalajara": "Guadalajara", "ciudad_de_mexico": "Ciudad de México",
               "monterrey": "Monterrey"}
    tablas = []
    for f in sorted(glob.glob(str(carpeta / "openmeteo_*.json"))):
        slug = os.path.basename(f).replace("openmeteo_", "").split("_2026")[0]
        with open(f, encoding="utf-8") as fh:              # E3: sin archivos abiertos (ResourceWarning)
            d = json.load(fh)["daily"]
        t = pd.DataFrame(d).rename(columns={"time": "fecha", "temperature_2m_max": "temp_max_c",
                                            "temperature_2m_min": "temp_min_c", "precipitation_sum": "lluvia_mm",
                                            "windspeed_10m_max": "viento_max_kmh"})
        t["ciudad"] = nombres[slug]
        t["fecha"] = pd.to_datetime(t["fecha"])
        t["clima_bronce_archivo"] = _rel(f)
        t["clima_bronce_posicion"] = t.index            # índice dentro de los arreglos daily
        tablas.append(t)
    return pd.concat(tablas, ignore_index=True)


# ------------------------------------------------------------------ fusión
def integrar(api: pd.DataFrame, legacy: pd.DataFrame):
    """Une A y B en el esquema canónico y resuelve duplicados.

    Regla: para un mismo post_id gana la fuente de mayor prioridad (API) y, dentro de la
    misma fuente, la captura más reciente (los votos crecen con el tiempo). Los campos que
    la versión ganadora trae vacíos se completan con la otra fuente (coalesce).
    Devuelve (posts_integrados, tabla_de_conflictos).
    """
    comunes = ["bronce_archivo", "bronce_linea", "post_id", "fuente", "capturado_en", "subreddit", "ciudad", "autor", "creado_local",
               "titulo", "texto", "score", "upvote_ratio", "num_comentarios", "flair"]
    extras = ["fecha_texto_original", "votos_texto_original", "conflicto_ciudad"]
    todo = pd.concat([api[comunes], legacy[comunes + extras]], ignore_index=True)
    todo["prioridad"] = todo["fuente"].map(C.PRIORIDAD_FUENTE)
    todo["titulo"] = todo["titulo"].map(limpiar_texto)
    todo["texto"] = todo["texto"].map(limpiar_texto)

    # Tabla de conflictos (E3: vectorizada; antes un bucle Python por post y por campo)
    con_id = todo[todo["post_id"].notna()]
    dup = con_id[con_id.duplicated("post_id", keep=False)]
    piezas = []
    for campo in ["score", "upvote_ratio", "num_comentarios", "titulo", "creado_local"]:
        v = dup[["post_id", "fuente", campo]].dropna()
        if campo == "creado_local":                    # el CSV guarda minutos y la API segundos
            v = v.assign(creado_local=v["creado_local"].dt.floor("min"))
        n = v.groupby("post_id")[campo].nunique()
        ids = n[n > 1].index
        if len(ids):
            g = v[v["post_id"].isin(ids)].groupby("post_id")
            piezas.append(pd.DataFrame({"post_id": ids, "campo": campo,
                                        "valores": g[campo].agg(lambda x: " | ".join(map(str, pd.unique(x)))).reindex(ids).values,
                                        "fuentes": g["fuente"].agg(" | ".join).reindex(ids).values,
                                        "regla": "prioridad API > captura reciente; respaldo por campo si el ganador es inválido"}))
    conflictos = pd.concat(piezas, ignore_index=True) if piezas else pd.DataFrame(
        columns=["post_id", "campo", "valores", "fuentes", "regla"])

    # E3: respaldo por campo. Un valor fuera de rango en la fuente prioritaria se anula antes del coalesce,
    # de modo que si la otra fuente trae un valor válido para ese post se usa ése (antes el post iba entero a cuarentena).
    todo["respaldo_campo"] = ""
    invalido = {"upvote_ratio": ~todo["upvote_ratio"].between(0, 1), "score": ~todo["score"].between(0, 100_000),
                "num_comentarios": ~todo["num_comentarios"].between(0, 50_000)}
    duplicado = todo["post_id"].notna() & todo.duplicated("post_id", keep=False)
    for campo, mal in invalido.items():
        marca = mal & todo[campo].notna() & duplicado
        alterno_valido = todo.loc[~mal & todo[campo].notna() & duplicado, "post_id"]
        marca &= todo["post_id"].isin(alterno_valido)
        todo.loc[marca, "respaldo_campo"] += campo + ";"
        todo.loc[marca, campo] = np.nan

    orden = todo.sort_values(["post_id", "prioridad", "capturado_en"], ascending=[True, False, False])
    sin_id = orden[orden["post_id"].isna()]
    con_id = orden[orden["post_id"].notna()]
    ganador = con_id.groupby("post_id", as_index=False).first()      # first() = primer valor no nulo -> coalesce
    fuentes = con_id.groupby("post_id")["fuente"].agg(lambda s: "+".join(sorted(set(s))))
    # linaje: el registro ganador conserva su propia referencia y la lista de todas las que contribuyeron
    con_id = con_id.assign(_ref=con_id["bronce_archivo"] + ":" + con_id["bronce_linea"].astype(str))
    refs = con_id.groupby("post_id")["_ref"].agg(lambda s: json.dumps(list(s)))
    ref_ganador = con_id.groupby("post_id")[["bronce_archivo", "bronce_linea"]].first()
    ganador["fuentes_origen"] = ganador["post_id"].map(fuentes)
    ganador["fuente"] = con_id.groupby("post_id")["fuente"].first().reindex(ganador["post_id"]).values
    ganador["bronce_archivo"] = ref_ganador["bronce_archivo"].reindex(ganador["post_id"]).values
    ganador["bronce_linea"] = ref_ganador["bronce_linea"].reindex(ganador["post_id"]).values
    ganador["bronce_refs"] = refs.reindex(ganador["post_id"]).values
    ganador["respaldo_campo"] = con_id.groupby("post_id")["respaldo_campo"].agg("".join).reindex(ganador["post_id"]).values
    sin_id = sin_id.assign(fuentes_origen=sin_id["fuente"],
                           bronce_refs=(sin_id["bronce_archivo"] + ":" + sin_id["bronce_linea"].astype(str)).map(lambda r: json.dumps([r])))
    posts = pd.concat([ganador, sin_id], ignore_index=True)
    posts["autor_hash"] = seudonimizar_serie(posts["autor"])
    posts = posts.drop(columns=["autor", "prioridad"])
    posts["fecha"] = posts["creado_local"].dt.normalize()
    return posts, conflictos


def unir_clima(posts: pd.DataFrame, clima: pd.DataFrame) -> pd.DataFrame:
    return posts.merge(clima, on=["ciudad", "fecha"], how="left", validate="many_to_one")
