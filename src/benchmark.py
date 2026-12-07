"""
E3 · Banco de pruebas de rendimiento (antes vs. después).

Ejecuta el pipeline de un directorio dado N veces, cada una en un proceso nuevo, y mide:
  - tiempo total de pared y tiempo por etapa (envolviendo las funciones de cada etapa)
  - memoria: pico de asignaciones de Python (tracemalloc) y RSS máximo del proceso
  - advertencias emitidas y registros enviados a cuarentena

Uso:
  python -m src.benchmark <dir_repo> <etiqueta> <repeticiones> <salida.json>
"""
import json
import os
import resource
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ETAPAS = {  # módulo: funciones envueltas (existen en ambas versiones)
    "ingesta": ["registrar_bronce"],
    "integracion": ["leer_api", "leer_legacy", "leer_clima", "integrar"],
    "calidad": ["puerta_de_calidad", "validar_contrato_plata"],
    "limpieza": ["imputar", "tratar_atipicos", "diagnosticar_mecanismo"],
    "geoespacial": ["cargar_municipios", "integrar"],
    "linaje": ["refs_posts", "refs_geo", "tabla_linaje", "verificar"],
    "mapas": ["mapa_estatico", "mapa_interactivo"],
}

HIJO = r'''
import importlib, json, os, resource, sys, time, tracemalloc, warnings, logging
sys.path.insert(0, os.getcwd())
logging.disable(logging.CRITICAL)
etapas = json.loads(sys.argv[1]); medir_memoria = sys.argv[2] == "1"; tiempos = {}
t_import = time.perf_counter()
from src import pipeline
t_import = time.perf_counter() - t_import
def envolver(mod, nombre):
    f = getattr(mod, nombre)
    clave = mod.__name__.split(".")[-1] + "." + nombre
    def g(*a, **k):
        t = time.perf_counter()
        try:
            return f(*a, **k)
        finally:
            tiempos[clave] = tiempos.get(clave, 0) + time.perf_counter() - t
    setattr(mod, nombre, g)
for m, fs in etapas.items():
    try:
        mod = importlib.import_module("src." + m)
    except ModuleNotFoundError:
        continue
    for n in fs:
        if hasattr(mod, n):
            envolver(mod, n)
with warnings.catch_warnings(record=True) as avisos:
    warnings.simplefilter("always")
    if medir_memoria:
        tracemalloc.start()
    t0 = time.perf_counter()
    res = pipeline.ejecutar()
    total = time.perf_counter() - t0
    pico = tracemalloc.get_traced_memory()[1] if medir_memoria else 0
    tracemalloc.stop()
print(json.dumps({"total_s": total, "import_s": t_import, "etapas_s": tiempos, "pico_python_mb": pico / 1e6,
                  "rss_max_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                  "advertencias": len(avisos), "tipos_advertencia": sorted({f"{type(a.message).__name__}: {str(a.message)[:90]}" for a in avisos}),
                  "cuarentena": res["puerta_calidad"]["cuarentena"]}))
'''


def _limpiar_caches(dir_repo):
    """Modo en frío: borra solo los artefactos de caché del pipeline optimizado (no datos)."""
    d = Path(dir_repo)
    for f in list((d / "data" / "cache").glob("*.parquet")) + list((d / "docs" / "E2" / "mapas").glob("*.huella")):
        f.unlink()


def _uno(dir_repo, memoria, frio=False):
    if frio:
        _limpiar_caches(dir_repo)
    p = subprocess.run([sys.executable, "-c", HIJO, json.dumps(ETAPAS), "1" if memoria else "0"], cwd=dir_repo,
                       capture_output=True, text=True, env={**os.environ, "PYTHONWARNINGS": "default"})
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def correr(dir_repo, reps, frio=False):
    """1 corrida de calentamiento + `reps` corridas de tiempo + 1 corrida de memoria (tracemalloc).
    frio=True borra las cachés antes de cada corrida (peor caso: primera ejecución)."""
    _uno(dir_repo, False, frio)
    corridas = [_uno(dir_repo, False, frio) for _ in range(reps)]
    memoria = _uno(dir_repo, True, frio)
    for c in corridas:
        c["pico_python_mb"] = memoria["pico_python_mb"]
    return corridas


def resumir(corridas):
    med = lambda xs: round(statistics.median(xs), 3)
    etapas = sorted({k for c in corridas for k in c["etapas_s"]})
    return {
        "repeticiones": len(corridas),
        "total_s_mediana": med([c["total_s"] for c in corridas]),
        "total_s_min": round(min(c["total_s"] for c in corridas), 3),
        "total_s_max": round(max(c["total_s"] for c in corridas), 3),
        "import_s_mediana": med([c["import_s"] for c in corridas]),
        "pico_python_mb_mediana": med([c["pico_python_mb"] for c in corridas]),
        "rss_max_mb_mediana": med([c["rss_max_mb"] for c in corridas]),
        "etapas_s_mediana": {e: med([c["etapas_s"].get(e, 0) for c in corridas]) for e in etapas},
        "advertencias": corridas[0]["advertencias"], "tipos_advertencia": corridas[0]["tipos_advertencia"],
        "cuarentena": corridas[0]["cuarentena"],
        "corridas": corridas,
    }


if __name__ == "__main__":
    dir_repo, etiqueta, reps, salida = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    frio = len(sys.argv) > 5 and sys.argv[5] == "frio"
    r = resumir(correr(dir_repo, reps, frio))
    r["modo"] = "frío (sin caché)" if frio else "caliente (caché vigente)"
    r["etiqueta"] = etiqueta
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(etiqueta, {k: r[k] for k in ["total_s_mediana", "pico_python_mb_mediana", "rss_max_mb_mediana", "advertencias", "cuarentena"]})
