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


def refs_posts(plata, tabla, claves):
    """Referencias Bronce de cada post que alimenta una fila de Oro agregada por `claves`."""
    p = plata.copy()
    p["id_linaje"] = [id_linaje(tabla, *v) for v in p[claves].astype(str).itertuples(index=False)]
    filas = []
    for r in p.itertuples(index=False):
        for ref in json.loads(r.bronce_refs):                      # todas las fuentes que aportaron al post
            archivo, linea = ref.rsplit(":", 1)
            filas.append((tabla, r.id_linaje, "plata/posts_clima_plata", r.post_id, "registro", archivo, f"linea {linea}"))
        filas.append((tabla, r.id_linaje, "plata/posts_clima_plata", r.post_id, "clima_diario",
                      r.clima_bronce_archivo, f"daily[{r.clima_bronce_posicion}]"))
    return p, filas


def refs_geo(plata_geo, tabla, claves):
    p = plata_geo.copy()
    p["id_linaje"] = [id_linaje(tabla, *v) for v in p[claves].astype(str).itertuples(index=False)]
    filas = []
    for r in p.itertuples(index=False):
        clave = f"{r.shapeID}|{r.mes}"
        filas.append((tabla, r.id_linaje, "plata/municipios_clima_plata", clave, "limite_municipal",
                      r.bronce_archivo, f"features[{r.bronce_indice}]"))
        filas.append((tabla, r.id_linaje, "plata/municipios_clima_plata", clave, "clima_mensual",
                      r.clima_bronce_archivo, f"registros[{r.clima_bronce_posicion}]"))
    return p, filas


def tabla_linaje(filas):
    man = ingesta.cargar_manifiesto()["archivos"]
    df = pd.DataFrame(filas, columns=["tabla_oro", "id_linaje", "capa_plata", "clave_plata", "rol",
                                      "bronce_archivo", "bronce_ubicacion"]).drop_duplicates()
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
