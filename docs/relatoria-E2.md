# Relatoría de etapa · E2

**Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2**
**Periodo de la etapa:** _completar_ · **Fecha de cierre:** _completar_
**Integrantes y roles:** José Carlos García Chávez (22460289) · _completar con el resto del equipo y su rol_

---

## 1. Qué nos propusimos

Sumar al observatorio una fuente especializada que aportara una dimensión que Reddit no tiene (el territorio), lograr que
cualquier número de la capa Oro se pudiera explicar hasta el dato crudo que lo originó, y dejar por escrito bajo qué
reglas legales y éticas usamos cada fuente.

## 2. Qué hicimos

1. **Elección de la fuente.** Optamos por la vía geoespacial: los posts de Reddit solo traen la ciudad, así que
   la pregunta natural era cuánto varía el clima dentro de cada zona metropolitana. Usamos los límites municipales de
   geoBoundaries (CC BY 4.0) y una consulta multi-punto a Open-Meteo con un punto por municipio.
2. **Procesamiento espacial.** Seleccionamos los 40 municipios de las cuatro zonas metro, calculamos áreas en una
   proyección métrica para México (EPSG:6372), verificamos con *point-in-polygon* que cada punto de consulta cayera en
   su municipio y medimos la distancia a la celda del reanálisis.
3. **Puerta de calidad geo.** Reutilizamos la puerta de Pandera de E1 con un esquema nuevo para datos geográficos.
4. **Linaje.** Diseñamos un manifiesto de ingesta con huellas SHA-256, propagamos la referencia exacta de Bronce hasta
   Plata y construimos una tabla de linaje con una fila por referencia, más columnas resumen en cada fila de Oro y una
   herramienta de rastreo.
5. **Ética y legalidad.** Revisamos los términos de uso y el `robots.txt` de cada fuente, sus licencias, los sesgos
   del proyecto y los controles de privacidad.
6. **Pruebas.** Pasamos de 11 a 22 pruebas automáticas.

## 3. Problemas encontrados y cómo se resolvieron

| Problema | Resolución |
|---|---|
| El sitio del INEGI y Overpass (OpenStreetMap) no eran accesibles desde el entorno de trabajo | Usamos geoBoundaries, que publica con licencia abierta los límites municipales de México (versión 2012 del World Bank) |
| Nombres de municipio repetidos en varios estados (Cuauhtémoc, Juárez, Guadalupe) | Selección por nombre **y** caja envolvente de cada zona metro; si falta un municipio, el pipeline se detiene |
| La consulta de clima y los límites traían ambos la columna `zona_metro` y la unión la duplicaba | Se toma la zona del catálogo de clima y se valida la coincidencia del nombre municipal en la puerta geo |
| Varias alcaldías pequeñas caen en la misma celda del reanálisis | Se marca `celda_compartida` y se documenta como sesgo de resolución |
| Mostrar el contenido crudo al rastrear exponía nombres de usuario | `rastrear()` oculta el usuario por defecto |
| Bronce debe ser inmutable, pero un error podría sobrescribir un archivo | El manifiesto guarda SHA-256 y el pipeline se detiene si la huella cambia |
| No se pudo subir el tag desde el entorno de trabajo | Los tags se crean desde la sección *Releases* de GitHub |

## 4. Aprendizajes

- La trazabilidad hay que diseñarla desde la ingesta: si Plata no conserva la línea de origen, después ya no se puede
  reconstruir.
- Un mismo "dato del clima de la ciudad" esconde diferencias de hasta 7 °C entre alcaldías; la dimensión espacial cambia
  la interpretación.
- `robots.txt` y los términos de uso son cosas distintas: un host de API puede prohibir la indexación y aun así permitir
  el uso programático dentro de sus límites.
- La privacidad también aplica a las herramientas internas (el rastreo), no solo a las tablas publicadas.

## 5. Pendientes para E3

- Sustituir las fuentes de Reddit simuladas por la extracción real en cuanto se aprueben las credenciales, y sacar
  `data/bronze/reddit/` del repositorio público.
- Actualizar los límites al Marco Geoestadístico vigente del INEGI.
- Guardar el clima municipal diario en Bronce (no solo el resumen mensual).
- Validar la detección de "tema clima" con una muestra etiquetada a mano.

## 6. Bitácora de commits de la etapa

_Completar con `git log --oneline e1..e2` al crear el tag._
