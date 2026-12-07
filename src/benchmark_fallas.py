"""
E3 · Inyección de fallas: ¿cómo reacciona cada versión del pipeline ante entradas defectuosas?

Para cada escenario se copia el repositorio a un directorio temporal, se inyecta la falla y se ejecuta el pipeline.
Resultados posibles:
  manejada          -> el pipeline termina y documenta el problema (cuarentena o mensaje claro)
  falla_cerrada     -> el pipeline se detiene a propósito con un mensaje explicativo (comportamiento seguro)
  caida             -> excepción no controlada (se pierde toda la ejecución)
  error_silencioso  -> termina "bien" pero el resultado viola una regla (lo peor)

Uso:  python -m src.benchmark_fallas <dir_repo> <etiqueta> <salida.json>
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd


def _copiar(origen):
    destino = Path(tempfile.mkdtemp()) / "repo"
    shutil.copytree(origen, destino, ignore=shutil.ignore_patterns(".git", "cache", "__pycache__", "*.huella"))
    return destino


def _correr(d):
    return subprocess.run([sys.executable, "-m", "src.pipeline"], cwd=d, capture_output=True, text=True)


def _sin_manifiesto(d):
    (d / "data" / "bronze" / "_manifiesto_ingesta.json").unlink(missing_ok=True)


def esc_json_truncado(d):
    _sin_manifiesto(d)
    f = d / "data" / "bronze" / "reddit" / "reddit_api_posts.jsonl"
    lineas = f.read_text(encoding="utf-8").splitlines(keepends=True)
    lineas[100] = lineas[100][:60] + "\n"                      # corte a la mitad (descarga interrumpida)
    f.write_text("".join(lineas), encoding="utf-8")


def esc_csv_campo_extra(d):
    _sin_manifiesto(d)
    f = d / "data" / "bronze" / "reddit" / "reddit_export_legacy.csv"
    lineas = f.read_text(encoding="utf-8").splitlines(keepends=True)
    lineas[50] = lineas[50].rstrip("\n") + ",campo_inesperado\n"
    f.write_text("".join(lineas), encoding="utf-8")


def esc_sin_salt(d):
    (d / ".env").write_text("# PII_SALT olvidado\n")


def esc_bronce_alterado(d):
    f = d / "data" / "bronze" / "reddit" / "reddit_export_legacy.csv"
    f.write_text(f.read_text(encoding="utf-8").replace(",29,86%,", ",9999,86%,", 1), encoding="utf-8")


ESCENARIOS = {
    "Línea JSON truncada en Bronce (API)": esc_json_truncado,
    "Fila CSV con un campo de más (legacy)": esc_csv_campo_extra,
    ".env sin PII_SALT": esc_sin_salt,
    "Archivo Bronce modificado después de su ingesta": esc_bronce_alterado,
}


def _hashes_sin_salt(d):
    """Detecta el error silencioso: autor_hash calculado sin salt."""
    p = pd.read_parquet(d / "data" / "plata" / "posts_clima_plata.parquet", columns=["autor_hash"])
    usuarios = pd.read_csv(d / "data" / "bronze" / "reddit" / "reddit_export_legacy.csv", usecols=["Usuario"],
                           dtype=str, on_bad_lines="skip")["Usuario"].dropna().unique()
    sin_salt = {hashlib.sha256(u.strip().lower().encode()).hexdigest() for u in usuarios}
    return bool(sin_salt & set(p["autor_hash"].dropna()))


def evaluar(dir_repo):
    out = []
    for nombre, inyectar in ESCENARIOS.items():
        d = _copiar(dir_repo)
        inyectar(d)
        r = _correr(d)
        err = (r.stderr.strip().splitlines() or [""])[-1][:200]
        if r.returncode == 0:
            if nombre.startswith(".env") and _hashes_sin_salt(d):
                res, detalle = "error_silencioso", "terminó y publicó autor_hash calculado SIN salt"
            else:
                q = pd.read_csv(d / "data" / "cuarentena" / "cuarentena_ultima.csv")
                ileg = q[q.get("etapa", pd.Series(dtype=str)) == "lectura_bronce"] if "etapa" in q else q.iloc[0:0]
                res, detalle = "manejada", f"terminó; {len(ileg)} línea(s) ilegible(s) en cuarentena con motivo"
        elif "Integridad" in r.stderr or "PII_SALT" in r.stderr:
            res, detalle = "falla_cerrada", err
        else:
            res, detalle = "caida", err
        out.append({"escenario": nombre, "resultado": res, "detalle": detalle})
        shutil.rmtree(d.parent, ignore_errors=True)
    return out


if __name__ == "__main__":
    dir_repo, etiqueta, salida = sys.argv[1:4]
    r = evaluar(Path(dir_repo).resolve())
    Path(salida).write_text(json.dumps({"etiqueta": etiqueta, "escenarios": r}, ensure_ascii=False, indent=2), encoding="utf-8")
    for x in r:
        print(f"{etiqueta:8} | {x['resultado']:16} | {x['escenario']} | {x['detalle'][:110]}")
