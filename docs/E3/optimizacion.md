# Optimización medida del pipeline (E3)

Método: cada versión se ejecutó en un proceso nuevo, 1 corrida de calentamiento + 5 corridas cronometradas + 1 corrida
con `tracemalloc` (`python -m src.benchmark`). La versión "antes" es el commit de la E2 (`815b441`). "Frío" borra las
cachés antes de cada corrida (primera ejecución o datos nuevos); "caliente" es una re-ejecución sin cambios en Bronce.
Mismo equipo, mismos datos Bronce. Datos crudos de cada corrida en `docs/E3/benchmark/`.

![Comparativa](comparativa_rendimiento.png)

## 1. Resumen

| Métrica | Antes (E2) | Después · frío | Δ | Después · caliente | Δ |
|---|---|---|---|---|---|
| Tiempo total, mediana (s) | 6.017 | 4.785 | -20 % | 2.198 | -63 % |
| Pico de memoria Python, tracemalloc (MB) | 90.002 | 94.157 | +5 % | 80.601 | -10 % |
| RSS máximo del proceso (MB) | 572.547 | 582.883 | +2 % | 436.445 | -24 % |
| Advertencias en tiempo de ejecución | 5 | 0 | -100 % | 0 | -100 % |
| Registros en cuarentena | 46 | 34 | -26 % | 34 | -26 % |

## 2. Tiempo por etapa

| Etapa (función) | Antes (s) | Después · frío (s) | Δ | Después · caliente (s) |
|---|---|---|---|---|
| `calidad.puerta_de_calidad` | 0.130 | 0.132 | +2 % | 0.126 |
| `calidad.validar_contrato_plata` | 0.045 | 0.051 | +13 % | 0.050 |
| `geoespacial.cargar_municipios` | 0.469 | 0.472 | +1 % | 0.039 |
| `geoespacial.integrar` | 0.032 | 0.032 | +0 % | 0.058 |
| `integracion.integrar` | 1.041 | 0.329 | -68 % | 0.327 |
| `integracion.leer_api` | 0.027 | 0.031 | +15 % | 0.030 |
| `limpieza.diagnosticar_mecanismo` | 0.111 | 0.101 | -9 % | 0.098 |
| `limpieza.tratar_atipicos` | 0.474 | 0.490 | +3 % | 0.474 |
| `linaje.refs_posts` | 0.201 | 0.072 | -64 % | 0.072 |
| `linaje.verificar` | 0.104 | 0.086 | -17 % | 0.081 |
| `mapas.mapa_estatico` | 2.318 | 1.987 | -14 % | 0.007 |
| `mapas.mapa_interactivo` | 0.230 | 0.092 | -60 % | 0.003 |

## 3. Reducción de errores: inyección de fallas (`python -m src.benchmark_fallas`)

Pendiente de ejecutar `python -m src.benchmark_fallas` en ambas versiones. Las pruebas automáticas de `tests/test_e3.py` ya verifican en la versión optimizada la falla cerrada sin salt y la tolerancia a líneas Bronce corruptas.

Leyenda: **manejada** = termina y documenta el problema en cuarentena · **falla_cerrada** = se detiene a propósito con
un mensaje claro · **caída** = excepción no controlada · **error_silencioso** = termina "bien" pero viola una regla.

## 4. Memoria de la capa Plata

Tipos categóricos en 19 columnas de baja cardinalidad: Plata pasa de **2.38 MB**
a **1.33 MB** en memoria.
