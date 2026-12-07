# Ficha técnica · Entrega E3

**Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2 · TecNM Instituto Tecnológico de Colima**
**Entrega:** E3 · Optimización medida y publicación del dataset (15 % de la Unidad 4)
**Tag del repositorio:** `e3`
**Integrantes:** José Carlos García Chávez (22460289) · _completar_

---

## 1. Objetivo

Optimizar formalmente el pipeline con un ciclo **medir → perfilar → optimizar → volver a medir**, demostrar mejoras
cuantitativas en tiempo, memoria y errores, y publicar el dataset curado con licencia abierta y su *datasheet*.

## 2. Cómo reproducir

```bash
pip install -r requirements.txt && cp .env.example .env      # PII_SALT de al menos 16 caracteres
git worktree add ../base 815b441 && cp .env ../base/          # versión "antes" (E2)
python -m src.benchmark ../base antes 5 docs/E3/benchmark/antes.json
python -m src.benchmark . despues_frio 5 docs/E3/benchmark/despues_frio.json frio
python -m src.benchmark . despues_caliente 5 docs/E3/benchmark/despues_caliente.json
python -m src.benchmark_fallas ../base antes docs/E3/benchmark/fallas_antes.json
python -m src.benchmark_fallas . despues docs/E3/benchmark/fallas_despues.json
python -m src.reporte_optimizacion                             # docs/E3/optimizacion.md + gráfica
python -m src.publicar                                         # publicacion/ + .zip del dataset
python -m pytest -q
```

## 3. Optimización medida

Reporte completo, con la tabla por etapa y la gráfica, en [`docs/E3/optimizacion.md`](optimizacion.md).

**Diagnóstico (cProfile sobre la versión E2).** El 40 % del tiempo se iba en dibujar los mapas (medición de texto con
*path effects*), seguido de la detección de conflictos en la integración (un bucle Python por post y por campo),
Isolation Forest (puntuaba los datos dos veces), la construcción del linaje (bucle por referencia) y el parseo del
GeoJSON nacional de 17 MB en cada corrida.

| Optimización | Técnica | Efecto medido |
|---|---|---|
| Conflictos de integración | Vectorización con `groupby().nunique()` | `integracion.integrar` 1.04 s → 0.33 s (−68 %) |
| Linaje | `explode` + construcción columnar en lugar de bucles | `linaje.refs_posts` 0.20 s → 0.07 s (−64 %) |
| Isolation Forest | Una sola pasada de puntuación (`score_samples < offset_` = `predict`) | Mismo resultado, sin la segunda inferencia |
| GeoJSON nacional | Lectura solo de las columnas necesarias + caché GeoParquet con clave = SHA-256 del Bronce | 0.47 s → 0 s en re-ejecución |
| Mapas | Etiquetas con recuadro en vez de *path effects* + regeneración solo si cambian los datos (huella) | 2.32 s → 1.99 s en frío; 0 s en caliente |
| Huellas SHA-256 | Memo por (ruta, tamaño, mtime) dentro de la ejecución | El GeoJSON de 17 MB se hashea 1 vez, no 3 |
| Seudonimización | El salt se lee una vez y cada usuario distinto se hashea una vez | Menos llamadas y sin lecturas repetidas de `.env` |
| Memoria de Plata | Tipos categóricos en 19 columnas de baja cardinalidad | 2.38 MB → 1.33 MB (−44 %) |

**Resultados globales (mediana de 5 corridas):**

| Métrica | Antes (E2) | Después · frío | Después · caliente |
|---|---|---|---|
| Tiempo total | 6.02 s | 4.79 s (−20 %) | **2.20 s (−63 %)** |
| RSS máximo del proceso | 573 MB | 583 MB (+2 %) | **436 MB (−24 %)** |
| Pico de memoria Python (tracemalloc) | 90.0 MB | 94.2 MB (+5 %) | **80.6 MB (−10 %)** |
| Advertencias en ejecución | 5 | **0** | **0** |
| Registros en cuarentena | 46 | **34 (−26 %)** | **34** |

En frío la memoria sube ligeramente porque se escribe la caché geoespacial; ese costo se paga una sola vez por lote de
Bronce. En la operación normal (re-ejecuciones sin datos nuevos) la mejora es de 63 % en tiempo y 24 % en RSS.

## 4. Reducción de errores

1. **Error de seguridad silencioso corregido.** Al perfilar se descubrió que la versión E2 aceptaba un `PII_SALT` vacío
   y publicaba `autor_hash` sin salt. Ahora el pipeline **falla cerrado**: si el salt falta o tiene menos de 16
   caracteres, se detiene con un mensaje claro. La Plata publicada se regeneró con salt secreto.
2. **Respaldo por campo en la integración.** Si la fuente prioritaria (API) trae un valor imposible y la otra fuente
   trae uno válido para el mismo post, se usa el válido y se registra en `respaldo_campo`. Resultado: **12 registros
   recuperados** y la cuarentena baja de 46 a 34, sin relajar ninguna regla.
3. **Bronce tolerante a líneas corruptas.** Una línea JSON truncada o una fila CSV con campos de más ya no tiran toda la
   ejecución: van a cuarentena con el motivo y la línea exacta.
4. **Cero advertencias.** Se cerraron los archivos que quedaban abiertos (4 `ResourceWarning`) y se cambiaron los
   mosaicos de CartoDB, que ahora exigen API key, por OpenStreetMap.
5. **Inyección de fallas.** `tests/test_e3.py` verifica en cada corrida que el pipeline falla cerrado sin salt y que
   una línea Bronce corrupta va a cuarentena sin detener la lectura. El script `python -m src.benchmark_fallas` compara
   ambas versiones con cuatro escenarios (JSON truncado, fila CSV con un campo de más, `.env` sin salt y Bronce
   alterado) y deja el resultado en la sección 3 de [`optimizacion.md`](optimizacion.md); queda pendiente ejecutarlo
   en un equipo del equipo.

## 5. Publicación del dataset

| Elemento | Ubicación |
|---|---|
| Dataset (CSV + Parquet + GeoJSON) | [`publicacion/observatorio-clima-urbano-mx/`](../../publicacion/observatorio-clima-urbano-mx/) |
| Paquete para el Release `e3` | `publicacion/observatorio-clima-urbano-mx-v1.0.0.zip` |
| Licencia | **CC BY 4.0** (`LICENSE.txt`), compatible con Open-Meteo y geoBoundaries |
| Diccionario de datos | `diccionario_datos.csv` (72 columnas: tipo, nulos y descripción) |
| Cita | `CITATION.cff` |
| Integridad | `SHA256SUMS.txt` |
| Datasheet | [`docs/E3/datasheet.md`](datasheet.md): motivación, composición, recolección, preprocesamiento, usos recomendados y no recomendados, distribución y mantenimiento |

El dataset separa el componente **real** (clima diario por ciudad, clima mensual de 40 municipios con geometría y
resumen por zona metro) del **sintético** (indicadores de Reddit simulados), que va en su propia carpeta con
advertencia y etiqueta en el diccionario.

## 6. Pruebas

`python -m pytest -q`: pruebas de E1, E2 y E3 (salt obligatorio, respaldo por campo, tolerancia a líneas corruptas,
paquete publicado íntegro y sin datos personales).

## 7. Lista de verificación

- [x] Comparativa cuantitativa antes vs. después: tiempo, memoria y errores
- [x] Dataset limpio publicado con licencia abierta (CC BY 4.0)
- [x] `docs/E3/datasheet.md` con las secciones de *Datasheets for Datasets*
- [x] Ficha (`docs/E3/ENTREGA.md`) y relatoría (`docs/relatoria-E3.md`)
- [ ] Tag `e3` (Release con el .zip adjunto) y registro en el formulario oficial
