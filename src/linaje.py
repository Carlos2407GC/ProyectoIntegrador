"""
E2 · Linaje y trazabilidad Oro -> Plata -> Bronce.

Cada fila de Oro lleva un `id_linaje` (hash estable de la tabla y su clave) y columnas de
resumen (archivos Bronce de origen, fechas de ingesta, id de ejecución). El detalle vive en
data/oro/linaje/linaje_oro.parquet, una fila por referencia a Bronce:

    tabla_oro | id_linaje | capa_plata | clave_plata | rol | bronce_archivo | bronce_ubicacion | fecha_ingesta | bronce_sha256

`rastrear(id_linaje)` devuelve esas referencias y el contenido crudo exacto en Bronce.

Uso:  python -m src.linaje <id_linaje>
"""
import hashlib
import json
import sys

import pandas as pd

from src import config as C, ingesta


def id_linaje(tabla, *clave):
    return hashlib.sha1(("|".join([tabla, *map(str, clave)])).encode()).hexdigest()[:16]


def _ids(df, tabla, claves):
    return [id_linaje(tabla, *v) for v in df[claves].astype(str).itertuples(index=False)]


def refs_posts(plata, tabla, claves):
    """Referencias Bronce de cada post que alimenta una fila de Oro agregada por `claves`.
    E3: vectorizado con explode (antes un bucle Python por post y por referencia)."""
    p = plata.copy()
    p["id_linaje"] = _ids(p, tabla, claves)
    reg = p[["id_linaje", "post_id", "bronce_refs"]].assign(ref=p["bronce_refs"].map(json.loads)).explode("ref")
    partes = reg["ref"].str.rsplit(":", n=1, expand=True)
    reg = pd.DataFrame({"tabla_oro": tabla, "id_linaje": reg["id_linaje"].values, "capa_plata": "plata/posts_clima_plata",
                        "clave_plata": reg["post_id"].values, "rol": "registro", "bronce_archivo": partes[0].values,
                        "bronce_ubicacion": "linea " + partes[1].values})
    cli = pd.DataFrame({"tabla_oro": tabla, "id_linaje": p["id_linaje"].values, "capa_plata": "plata/posts_clima_plata",
                        "clave_plata": p["post_id"].values, "rol": "clima_diario",
                        "bronce_archivo": p["clima_bronce_archivo"].values,
                        "bronce_ubicacion": "daily[" + p["clima_bronce_posicion"].astype(str).values + "]"})
    return p, pd.concat([reg, cli], ignore_index=True)


def refs_geo(plata_geo, tabla, claves):
    p = pd.DataFrame(plata_geo.drop(columns="geometry", errors="ignore")).copy()
    p["id_linaje"] = _ids(p, tabla, claves)
    clave = p["shapeID"].astype(str) + "|" + p["mes"].astype(str)
    lim = pd.DataFrame({"tabla_oro": tabla, "id_linaje": p["id_linaje"], "capa_plata": "plata/municipios_clima_plata",
                        "clave_plata": clave, "rol": "limite_municipal", "bronce_archivo": p["bronce_archivo"],
                        "bronce_ubicacion": "features[" + p["bronce_indice"].astype(str) + "]"})
    cli = lim.assign(rol="clima_mensual", bronce_archivo=p["clima_bronce_archivo"],
                     bronce_ubicacion="registros[" + p["clima_bronce_posicion"].astype(str) + "]")
    return p, pd.concat([lim, cli], ignore_index=True)


def tabla_linaje(filas):
    man = ingesta.cargar_manifiesto()["archivos"]
    df = pd.concat(filas, ignore_index=True).drop_duplicates()
    df["fecha_ingesta"] = df["bronce_archivo"].map(lambda a: man[a]["fecha_ingesta"])
    df["bronce_sha256"] = df["bronce_archivo"].map(lambda a: man[a]["sha256"])
    return df


def resumen_por_fila(lin):
    """Columnas de linaje que se adjuntan a cada fila de Oro."""
    g = lin.groupby("id_linaje")
    return pd.DataFrame({
        "linaje_n_registros_plata": g["clave_plata"].nunique(),
        "linaje_n_refs_bronce": g.size(),
        "linaje_archivos_bronce": g["bronce_archivo"].agg(lambda s: json.dumps(sorted(set(s)))),
        "linaje_fecha_ingesta_min": g["fecha_ingesta"].min(),
        "linaje_fecha_ingesta_max": g["fecha_ingesta"].max(),
    })


# ------------------------------------------------------------------ consulta
def _ocultar_autor(archivo, linea):
    """Bronce conserva el dato crudo (acceso restringido); al mostrarlo se oculta el usuario (PII)."""
    if archivo.endswith(".jsonl"):
        r = json.loads(linea)
        if r.get("data", {}).get("author"):
            r["data"]["author"] = "[oculto]"
        return json.dumps(r, ensure_ascii=False)
    if archivo.endswith(".csv"):
        import csv, io
        campos = next(csv.reader(io.StringIO(linea)))
        campos[2] = "[oculto]"                                     # columna Usuario
        out = io.StringIO(); csv.writer(out, lineterminator="").writerow(campos)
        return out.getvalue()
    return linea


def _leer_ref(archivo, ubicacion, ocultar_pii=True):
    ruta = C.RAIZ / archivo
    if ubicacion.startswith("linea "):
        n = int(ubicacion.split()[1])
        with open(ruta, encoding="utf-8") as f:
            for i, linea in enumerate(f, start=1):
                if i == n:
                    linea = linea.rstrip("\n")
                    return _ocultar_autor(archivo, linea) if ocultar_pii else linea
    doc = json.loads(ruta.read_text(encoding="utf-8"))
    if ubicacion.startswith("daily["):
        i = int(ubicacion[6:-1])
        return json.dumps({k: v[i] for k, v in doc["daily"].items()}, ensure_ascii=False)
    if ubicacion.startswith("features["):
        f = doc["features"][int(ubicacion[9:-1])]
        return json.dumps(f["properties"], ensure_ascii=False) + " (+ geometría)"
    if ubicacion.startswith("registros["):
        return json.dumps(doc["registros"][int(ubicacion[10:-1])], ensure_ascii=False)
    raise ValueError(ubicacion)


def rastrear(id_lin, con_contenido=True, maximo=None, ocultar_pii=True):
    lin = pd.read_parquet(C.LINAJE / "linaje_oro.parquet")
    r = lin[lin["id_linaje"] == id_lin].copy()
    if maximo:
        r = r.head(maximo)
    if con_contenido:
        r["contenido_bronce"] = [_leer_ref(a, u, ocultar_pii) for a, u in zip(r["bronce_archivo"], r["bronce_ubicacion"])]
    return r


def verificar():
    """Cada fila de cada tabla Oro tiene linaje, y cada referencia existe en Bronce con huella íntegra."""
    lin = pd.read_parquet(C.LINAJE / "linaje_oro.parquet")
    man = ingesta.cargar_manifiesto()["archivos"]
    problemas = []
    for archivo in C.ORO.glob("*.parquet"):
        oro = pd.read_parquet(archivo)
        sin = set(oro["id_linaje"]) - set(lin["id_linaje"])
        if sin:
            problemas.append(f"{archivo.name}: {len(sin)} filas sin linaje")
    for a in lin["bronce_archivo"].unique():
        if ingesta.sha256(C.RAIZ / a) != man[a]["sha256"]:
            problemas.append(f"{a}: huella SHA-256 distinta a la de ingesta")
    return problemas


if __name__ == "__main__":
    pd.set_option("display.max_colwidth", 140, "display.width", 200)
    print(rastrear(sys.argv[1], maximo=int(sys.argv[2]) if len(sys.argv) > 2 else None).to_string(index=False))
