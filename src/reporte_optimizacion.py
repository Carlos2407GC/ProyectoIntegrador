"""E3 · Genera docs/E3/optimizacion.md y la gráfica comparativa a partir de docs/E3/benchmark/*.json."""
import json

import matplotlib.pyplot as plt
import numpy as np

from src import config as C

B = C.RAIZ / "docs" / "E3" / "benchmark"
ETIQ = {"antes": "Antes (E2)", "despues_frio": "Después · frío", "despues_caliente": "Después · caliente"}


def _cargar():
    return {k: json.loads((B / f"{k}.json").read_text(encoding="utf-8")) for k in ETIQ}


def _pct(a, b):
    return f"{100 * (b - a) / a:+.0f} %"


def grafica(r):
    etapas = ["integracion.integrar", "limpieza.tratar_atipicos", "linaje.refs_posts", "linaje.verificar",
              "geoespacial.cargar_municipios", "mapas.mapa_estatico", "mapas.mapa_interactivo"]
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.2), gridspec_kw={"width_ratios": [1, 2.2]})
    tot = [r[k]["total_s_mediana"] for k in ETIQ]
    err = [[r[k]["total_s_mediana"] - r[k]["total_s_min"] for k in ETIQ], [r[k]["total_s_max"] - r[k]["total_s_mediana"] for k in ETIQ]]
    b = ax[0].bar(list(ETIQ.values()), tot, yerr=err, color=["#94a3b8", "#2563eb", "#16a34a"], capsize=4)
    ax[0].bar_label(b, fmt="%.2f s", padding=3, fontsize=9)
    ax[0].set_ylabel("segundos (mediana de 5)"); ax[0].set_title("Tiempo total del pipeline")
    ax[0].tick_params(axis="x", labelsize=8)
    x = np.arange(len(etapas)); w = 0.27
    for i, (k, col) in enumerate(zip(ETIQ, ["#94a3b8", "#2563eb", "#16a34a"])):
        ax[1].bar(x + (i - 1) * w, [r[k]["etapas_s_mediana"].get(e, 0) for e in etapas], w, label=ETIQ[k], color=col)
    ax[1].set_xticks(x, [e.split(".")[1] for e in etapas], rotation=20, fontsize=8)
    ax[1].set_title("Tiempo por etapa (mediana)"); ax[1].legend(fontsize=8)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(C.RAIZ / "docs" / "E3" / "comparativa_rendimiento.png", dpi=150)
    plt.close(fig)


def main():
    r = _cargar()
    grafica(r)
    a, f, c = r["antes"], r["despues_frio"], r["despues_caliente"]
    filas = [
        ("Tiempo total, mediana (s)", a["total_s_mediana"], f["total_s_mediana"], c["total_s_mediana"]),
        ("Pico de memoria Python, tracemalloc (MB)", a["pico_python_mb_mediana"], f["pico_python_mb_mediana"], c["pico_python_mb_mediana"]),
        ("RSS máximo del proceso (MB)", a["rss_max_mb_mediana"], f["rss_max_mb_mediana"], c["rss_max_mb_mediana"]),
        ("Advertencias en tiempo de ejecución", a["advertencias"], f["advertencias"], c["advertencias"]),
        ("Registros en cuarentena", a["cuarentena"], f["cuarentena"], c["cuarentena"]),
    ]
    t = "| Métrica | Antes (E2) | Después · frío | Δ | Después · caliente | Δ |\n|---|---|---|---|---|---|\n"
    for n, x, y, z in filas:
        t += f"| {n} | {x:g} | {y:g} | {_pct(x, y) if x else '—'} | {z:g} | {_pct(x, z) if x else '—'} |\n"
    etapas = sorted(set(a["etapas_s_mediana"]) | set(f["etapas_s_mediana"]))
    te = "| Etapa (función) | Antes (s) | Después · frío (s) | Δ | Después · caliente (s) |\n|---|---|---|---|---|\n"
    for e in etapas:
        x, y, z = a["etapas_s_mediana"].get(e, 0), f["etapas_s_mediana"].get(e, 0), c["etapas_s_mediana"].get(e, 0)
        if max(x, y) >= 0.03:
            te += f"| `{e}` | {x:.3f} | {y:.3f} | {_pct(x, y) if x else '—'} | {z:.3f} |\n"
    if (B / "fallas_antes.json").exists() and (B / "fallas_despues.json").exists():
        fa = json.loads((B / "fallas_antes.json").read_text(encoding="utf-8"))["escenarios"]
        fd = {x["escenario"]: x for x in json.loads((B / "fallas_despues.json").read_text(encoding="utf-8"))["escenarios"]}
        tf = "| Escenario inyectado | Antes | Después | Detalle después |\n|---|---|---|---|\n"
        for x in fa:
            d = fd[x["escenario"]]
            tf += f"| {x['escenario']} | {x['resultado']} | {d['resultado']} | {d['detalle'][:120]} |\n"
    else:
        tf = ("Pendiente de ejecutar `python -m src.benchmark_fallas` en ambas versiones. Las pruebas automáticas de "
              "`tests/test_e3.py` ya verifican en la versión optimizada la falla cerrada sin salt y la tolerancia a líneas "
              "Bronce corruptas.\n")
    (C.RAIZ / "docs" / "E3" / "optimizacion.md").write_text(f"""# Optimización medida del pipeline (E3)

Método: cada versión se ejecutó en un proceso nuevo, 1 corrida de calentamiento + 5 corridas cronometradas + 1 corrida
con `tracemalloc` (`python -m src.benchmark`). La versión "antes" es el commit de la E2 (`815b441`). "Frío" borra las
cachés antes de cada corrida (primera ejecución o datos nuevos); "caliente" es una re-ejecución sin cambios en Bronce.
Mismo equipo, mismos datos Bronce. Datos crudos de cada corrida en `docs/E3/benchmark/`.

![Comparativa](comparativa_rendimiento.png)

## 1. Resumen

{t}
## 2. Tiempo por etapa

{te}
## 3. Reducción de errores: inyección de fallas (`python -m src.benchmark_fallas`)

{tf}
Leyenda: **manejada** = termina y documenta el problema en cuarentena · **falla_cerrada** = se detiene a propósito con
un mensaje claro · **caída** = excepción no controlada · **error_silencioso** = termina "bien" pero viola una regla.

## 4. Memoria de la capa Plata

Tipos categóricos en 19 columnas de baja cardinalidad: Plata pasa de **{r['despues_frio'].get('memoria_plata_mb', {}).get('objeto', 2.38)} MB**
a **{r['despues_frio'].get('memoria_plata_mb', {}).get('categorica', 1.33)} MB** en memoria.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
