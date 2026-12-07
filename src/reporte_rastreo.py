"""Genera docs/E2/reportes/ejemplo_rastreo.md (evidencia de trazabilidad).  python -m src.reporte_rastreo"""
import json

import pandas as pd

from src import config as C, linaje


def _tabla(df, cols):
    h = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for _, x in df.iterrows():
        h += "| " + " | ".join(str(x[c]).replace("|", "\\|")[:170] for c in cols) + " |\n"
    return h


def main():
    d = pd.read_parquet(C.ORO / "actividad_clima_ciudad_dia.parquet")
    fila = d[d.ciudad == "Colima"].sort_values(["n_posts", "fecha"]).iloc[2]
    r = linaje.rastrear(fila.id_linaje)
    m = pd.read_parquet(C.ORO / "clima_municipal_mes.parquet")
    fm = m[(m.municipio == "Coquimatlán") & (m.mes == "2026-11")].iloc[0]
    rm = linaje.rastrear(fm.id_linaje)
    cols = ["clave_plata", "rol", "bronce_archivo", "bronce_ubicacion", "fecha_ingesta", "contenido_bronce"]
    md = f"""# Ejemplo de rastreo Oro → Plata → Bronce

Generado con `python -m src.reporte_rastreo` (usa `linaje.rastrear`) sobre la ejecución `{fila.id_ejecucion}`.
Al mostrar el contenido crudo se oculta el usuario (`[oculto]`); el dato original permanece solo en Bronce.

## 1. Fila de Oro `actividad_clima_ciudad_dia`

| ciudad | fecha | n_posts | pct_posts_clima | temp_max_c | id_linaje | ingesta mín. | ingesta máx. |
|---|---|---|---|---|---|---|---|
| {fila.ciudad} | {fila.fecha:%Y-%m-%d} | {fila.n_posts} | {fila.pct_posts_clima} | {fila.temp_max_c} | `{fila.id_linaje}` | {fila.linaje_fecha_ingesta_min} | {fila.linaje_fecha_ingesta_max} |

Archivos Bronce de origen: {", ".join(f"`{a}`" for a in json.loads(fila.linaje_archivos_bronce))}

{_tabla(r, cols)}
## 2. Fila de Oro `clima_municipal_mes` (fuente geoespacial)

| municipio | zona_metro | mes | temp_max_media_c | anomalia_tmax_c | id_linaje |
|---|---|---|---|---|---|
| {fm.municipio} | {fm.zona_metro} | {fm.mes} | {fm.temp_max_media_c} | {fm.anomalia_tmax_c} | `{fm.id_linaje}` |

{_tabla(rm, cols)}
La huella `bronce_sha256` de cada referencia (en `data/oro/linaje/linaje_oro.parquet`) coincide con la registrada
en `data/bronze/_manifiesto_ingesta.json`; `linaje.verificar()` lo comprueba en cada ejecución.
"""
    (C.RAIZ / "docs" / "E2" / "reportes" / "ejemplo_rastreo.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
