# Relatoría de etapa · E1

**Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2**
**Periodo de la etapa:** _completar_ · **Fecha de cierre:** _completar_
**Integrantes y roles:** José Carlos García Chávez (22460289) · _completar con el resto del equipo y su rol_

---

## 1. Qué nos propusimos

Pasar de una capa Bronce con datos crudos de varias fuentes a capas **Plata** (registro limpio, validado y sin
PII en claro) y **Oro** (agregados listos para análisis), con un proceso reproducible que se ejecute con un solo
comando y que nunca pierda registros sin dejar rastro.

## 2. Qué hicimos

1. **Inventario de fuentes.** Reconocimos tres fuentes con esquemas incompatibles: el volcado JSON de la API de
   Reddit, una exportación CSV de la herramienta que usábamos antes y el clima diario de Open-Meteo.
2. **Integración.** Definimos un esquema canónico y escribimos un lector por fuente. Las decisiones más
   discutidas fueron qué hacer con los 854 posts que aparecen en ambas fuentes con votos distintos (gana la API
   por ser la captura más reciente) y qué hacer cuando la ciudad capturada a mano no coincide con el subreddit
   (gana el subreddit, que es un dato del sistema).
3. **Puerta de Calidad.** Implementamos dos esquemas de Pandera: uno de entrada, que separa los registros
   inválidos hacia cuarentena con el motivo de cada regla violada, y un contrato estricto de Plata que detiene el
   pipeline si algo sale con un tipo o una columna inesperada.
4. **Limpieza estadística.** Diagnosticamos el mecanismo de cada faltante antes de imputar, comparamos tres
   detectores de atípicos y decidimos conservar los posts virales en lugar de eliminarlos.
5. **Transformación y reducción.** Normalizamos, discretizamos con jerarquías conceptuales y agregamos a nivel
   ciudad-día y ciudad-semana para la capa Oro.
6. **Pruebas.** Añadimos 11 pruebas, entre ellas una que comprueba que `Plata + cuarentena = registros integrados`.

## 3. Problemas encontrados y cómo se resolvieron

| Problema | Resolución |
|---|---|
| Reddit cerró el acceso de autoservicio a la API (nov-2025) | Simulamos las fuentes A y B con la misma estructura de la API y del export, con semilla fija; el pipeline no depende de ello |
| `pd.to_datetime` fallaba con marcas ISO sin microsegundos | Se fijó `format="ISO8601"` |
| Pandera entrega los casos de fallo con tipo `str` de pandas 3 y los `NaN` rompían la concatenación del motivo | Se construye el motivo con `.map(str)` |
| 836 "conflictos" de fecha que no lo eran: el CSV guarda minutos y la API segundos | La comparación de fechas se hace a nivel de minuto; quedaron 4 conflictos reales |
| `num_comentarios` parecía MAR porque solo falta en la API | Se diagnosticó dentro de la API, donde resultó MCAR |
| `texto` faltante no se explicaba con ninguna variable | Se clasificó como MNAR por conocimiento del dominio (la moderación depende del contenido) y no se imputa |

## 4. Aprendizajes

- Diagnosticar antes de imputar cambia la decisión: las tres variables con faltantes terminaron con tres
  tratamientos distintos.
- Un atípico no es un error: los valores imposibles se van a cuarentena; los extremos legítimos se marcan.
- La validación *lazy* de Pandera es clave para la cuarentena, porque reporta todas las reglas que viola cada
  registro y no solo la primera.
- Conviene distinguir entre fallas de los datos (cuarentena) y fallas del pipeline (contrato de Plata que detiene la ejecución).

## 5. Pendientes para E2

- Sustituir las fuentes simuladas por la extracción real con PRAW en cuanto se aprueben las credenciales.
- Cuando el registro ganador (API) es inválido pero la otra fuente trae un valor válido, hoy el post va a
  cuarentena completo; evaluar una regla de respaldo campo por campo.
- Agregar detección de sentimiento sobre `titulo` y `texto` para la capa Oro.
- Programar la ejecución periódica del pipeline y conservar el histórico de cuarentenas.

## 6. Bitácora de commits de la etapa

_Completar con `git log --oneline e0..e1` al crear el tag._
