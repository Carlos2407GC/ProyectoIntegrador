# Relatoría de etapa · E3

**Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2**
**Periodo de la etapa:** _completar_ · **Fecha de cierre:** _completar_
**Integrantes y roles:** José Carlos García Chávez (22460289) · _completar con el resto del equipo y su rol_

---

## 1. Qué nos propusimos

Demostrar con números, y no con impresiones, que el pipeline mejoró, y dejar el dataset listo para que otras personas
lo usen sin tener que preguntarnos nada.

## 2. Qué hicimos

1. **Línea base reproducible.** Congelamos la versión de E2 (commit `815b441`) en un *worktree* y construimos un banco
   de pruebas (`src/benchmark.py`) que corre cada versión en un proceso nuevo: 1 calentamiento, 5 corridas
   cronometradas por etapa y 1 corrida con `tracemalloc`.
2. **Perfilado.** Con `cProfile` ubicamos los cuellos de botella: mapas, detección de conflictos, Isolation Forest,
   linaje y lectura del GeoJSON nacional.
3. **Optimización.** Vectorizamos, eliminamos trabajo repetido (doble puntuación, triple hash, re-dibujado de mapas,
   re-parseo del GeoJSON) y redujimos memoria con tipos categóricos.
4. **Errores.** Corregimos un error de seguridad silencioso (salt vacío aceptado), recuperamos 12 registros con una
   regla de respaldo por campo, hicimos tolerante la lectura de Bronce y dejamos el pipeline sin advertencias. Medimos
   la robustez con un experimento de inyección de fallas.
5. **Publicación.** Generamos el paquete del dataset (CSV, Parquet, GeoJSON, diccionario, licencia, cita y sumas
   SHA-256) y redactamos el *datasheet*.

## 3. Problemas encontrados y cómo se resolvieron

| Problema | Resolución |
|---|---|
| `tracemalloc` inflaba los tiempos 3-4 veces | Se separaron las corridas de tiempo de la corrida de memoria |
| Con caché, comparar "antes" y "después" podía ser engañoso | Se reportan dos escenarios: frío (sin caché) y caliente (re-ejecución) |
| El pipeline de E2 corrió sin `.env` y publicó hashes sin salt | Falla cerrada si el salt falta o es débil; se regeneraron Plata y Oro |
| El contrato estricto de Plata rechazaba columnas categóricas | El contrato valida los valores; Parquet conserva el tipo categórico |
| Publicar datos sintéticos podía confundir a terceros | Carpeta separada, advertencia, etiqueta en el diccionario y sección de usos no recomendados |
| El GeoJSON nacional se parseaba completo en cada corrida | Caché GeoParquet con la huella SHA-256 del Bronce como clave: si el crudo cambia, la caché se invalida sola |

## 4. Aprendizajes

- Sin línea base no hay optimización, solo cambios. Medir primero evitó optimizar lo que no importaba (Isolation Forest
  pesaba mucho menos que los mapas).
- Perfilar también encuentra errores: el salt vacío apareció revisando por qué cambiaban los hashes.
- Las cachés deben llevar como clave la huella de sus insumos; si no, se vuelven una fuente de errores.
- En frío no siempre se gana memoria; hay que reportar ambos escenarios con honestidad.
- Un dataset publicado vale lo que su documentación: el *datasheet* obliga a decir para qué **no** sirve.

## 5. Pendientes

- Sustituir el componente sintético por datos reales de Reddit (versión 2.0.0 del dataset).
- Publicar también el dataset en un repositorio con DOI (Zenodo) para que sea citable de forma permanente.
- Ejecutar el banco de pruebas en integración continua para detectar regresiones de rendimiento.

## 6. Bitácora de commits de la etapa

_Completar con `git log --oneline e2..e3` al crear el tag._
