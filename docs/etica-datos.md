# Declaración de Ética y Legalidad de Datos

**Proyecto Integrador · Observatorio de conversación ciudadana y clima urbano**
Ingeniería de Datos (ATD-2602) · Grupo LCS2 · TecNM Instituto Tecnológico de Colima
Versión 1.0 · 7 de diciembre de 2026 · Responsables: _equipo del proyecto_

---

## 1. Propósito y alcance

El observatorio estudia, con fines **académicos y no comerciales**, si la conversación pública sobre el clima en
comunidades de Reddit de cuatro zonas metropolitanas (Colima, Guadalajara, Ciudad de México y Monterrey) se relaciona
con las condiciones meteorológicas y con la heterogeneidad térmica entre municipios. El análisis es siempre
**agregado** (ciudad-día, ciudad-mes, municipio-mes); el proyecto no perfila, identifica ni evalúa a personas.

## 2. Inventario de fuentes, términos y licencias

| Fuente | Acceso | Licencia / términos | Uso permitido para el proyecto | Atribución requerida |
|---|---|---|---|---|
| Reddit (posts de r/Colima, r/Guadalajara, r/mexicocity, r/Monterrey) | Data API oficial con OAuth 2.0 (PRAW). **En este repositorio los datos son simulados** | Reddit Data API Terms, Developer Terms y Responsible Builder Policy | Investigación académica no comercial con credenciales aprobadas, respetando los límites de tasa | Mencionar a Reddit como fuente; no redistribuir el contenido crudo |
| Open-Meteo Historical Weather API | HTTP GET sin clave | Datos CC BY 4.0; nivel gratuito solo no comercial | Uso educativo no comercial (< 10,000 llamadas/día, 5,000/hora, 600/min). El proyecto hace menos de 10 llamadas por lote | "Weather data by Open-Meteo.com" (CC BY 4.0) |
| geoBoundaries gbOpen MEX ADM2 (origen: World Bank, municipios 2012) | Descarga directa del archivo publicado | CC BY 4.0 | Uso, transformación y redistribución con atribución | Runfola et al. (2020), geoBoundaries; World Bank |

**Reddit.** Desde la Responsible Builder Policy (noviembre de 2025), las credenciales nuevas de la API requieren
aprobación previa. Mientras no se obtengan, el repositorio usa fuentes **simuladas** con la misma estructura de la API
(`src/simulacion/`), declaradas en el manifiesto de ingesta. Con datos reales, el proyecto se compromete a:
(a) usar solo la API autenticada con un User-Agent descriptivo y respetar el límite de 100 consultas por minuto por
client_id; (b) no publicar texto ni nombres de usuario crudos; (c) eliminar de todas las capas el contenido que sus
autores borren en Reddit (el pipeline ya marca `texto_eliminado` y no lo imputa); (d) no usar los datos para entrenar
modelos comerciales ni venderlos.

**Licencia de los productos derivados.** Las tablas de Oro y los mapas se publican bajo CC BY 4.0, con las atribuciones
de Open-Meteo y geoBoundaries que ya aparecen en el pie de cada mapa.

## 3. Análisis de `robots.txt`

| Sitio | Resultado | Interpretación para el proyecto |
|---|---|---|
| `www.reddit.com/robots.txt` | Desde julio de 2024 prohíbe el rastreo a todos los agentes (`Disallow: /`) salvo acuerdos | **No se hace web scraping de Reddit.** El acceso es únicamente por la Data API oficial, sujeta a sus términos |
| `open-meteo.com/robots.txt` | `User-agent: *` · `Allow: /` | Sin restricciones para el sitio informativo |
| `archive-api.open-meteo.com/robots.txt` | `User-agent: *` · `Disallow: /` | El host de la API no debe rastrearse ni indexarse. El proyecto no rastrea: hace llamadas documentadas a un endpoint diseñado para consumo programático, dentro de los límites de sus términos y con resultados guardados en Bronce para no repetir solicitudes |
| `media.githubusercontent.com` (geoBoundaries) | No aplica | Descarga directa de un archivo publicado con licencia abierta; no hay rastreo de páginas |

`robots.txt` regula a rastreadores y no sustituye a los términos de uso; por eso el proyecto revisa ambos y aplica el
más restrictivo.

## 4. Privacidad y protección de datos personales

**Marco legal.** En México rige la nueva Ley Federal de Protección de Datos Personales en Posesión de los Particulares
(DOF 20-03-2025), cuya autoridad es la Secretaría Anticorrupción y Buen Gobierno. Como referencia de buenas prácticas
se consideran los principios del GDPR (minimización, limitación de la finalidad, seudonimización, artículo 4(5)).

**Controles implementados en el pipeline**

| Riesgo | Control | Dónde |
|---|---|---|
| Nombre de usuario (PII directa) | SHA-256 con salt secreto en `.env` (no versionado); en Plata solo existe `autor_hash` | `src/integracion.py` |
| Re-identificación por el salt | Salt aleatorio de 256 bits, distinto del usado en clase; nunca se publica | `.env` |
| Texto libre con datos personales | El texto permanece solo en Plata; Oro no contiene texto, títulos, ids ni autores (verificado por prueba automática) | `tests/test_e2.py::test_oro_sin_datos_personales` |
| Celdas pequeñas que permitirían inferir individuos | `baja_confianza = True` si una celda de Oro agrega menos de 5 registros; esas celdas no se publican sin agregar | `src/pipeline.py` |
| Exposición al rastrear el linaje | `linaje.rastrear()` oculta el usuario al mostrar el contenido crudo | `src/linaje.py` |
| Bronce con datos crudos | Con datos reales, `data/bronze/reddit/` se excluye del repositorio público y se almacena con acceso restringido | `.gitignore` (ver §6) |
| Datos geoespaciales | Solo límites administrativos y clima por municipio; ninguna coordenada se asocia a personas | `src/geoespacial.py` |

**Derechos ARCO y "derecho al olvido".** Una solicitud de cancelación se atiende así: (1) se calcula el hash del
usuario y se localizan sus registros con el linaje; (2) se genera un nuevo lote Bronce sin esos registros (Bronce es
inmutable, así que se reemplaza por versión y el manifiesto registra la sustitución); (3) se reprocesa el pipeline para
que Plata y Oro dejen de incluirlos; (4) se documenta la atención en la bitácora.

## 5. Sesgos identificados y mitigación

| Sesgo | Descripción | Mitigación |
|---|---|---|
| Representatividad | Los usuarios de Reddit no representan a la población (más jóvenes, urbanos, con acceso a internet y escolaridad alta) | Las conclusiones se formulan como "conversación en Reddit", nunca como "opinión de la ciudad" |
| Tamaño desigual de comunidades | r/mexicocity genera unas 3 veces más posts que r/Colima | Se usan porcentajes (`pct_posts_clima`) y se reporta `n_posts` junto a cada indicador |
| Moderación (MNAR) | Los posts eliminados por moderación no son aleatorios | No se imputan; se reporta la proporción eliminada |
| Lenguaje | La detección de "tema clima" usa palabras clave en español y omite ironía, regionalismos y otros idiomas | Se documenta la expresión regular; en E3 se validará con una muestra etiquetada a mano |
| Resolución del reanálisis | La celda de Open-Meteo es más gruesa que algunas alcaldías: 16 de 80 registros municipio-mes comparten celda con un vecino | Se marca `celda_compartida`; la puerta geo rechaza celdas a más de 15 km del municipio |
| Punto representativo | El clima se toma en un punto por municipio, no ponderado por población | La media metropolitana se pondera por área y se reporta el rango intraurbano |
| Límites de 2012 | geoBoundaries usa municipios de 2012 (World Bank) | Se documenta; actualizar con el Marco Geoestadístico vigente del INEGI cuando el acceso lo permita |
| Datos simulados | Las fuentes de Reddit en este repositorio son sintéticas | Se declara en el manifiesto, en cada ficha y en esta declaración; ningún hallazgo sobre Reddit se presenta como real |
| Ventana corta | Solo octubre y noviembre de 2026 | Las correlaciones se presentan como exploratorias |

## 6. Compromisos operativos

1. Cada archivo nuevo en Bronce se registra en `data/bronze/_manifiesto_ingesta.json` con fuente, licencia, fecha de
   ingesta y huella SHA-256 antes de procesarse.
2. Con credenciales reales se añadirá `data/bronze/reddit/` a `.gitignore` y los datos crudos se guardarán fuera del
   repositorio público.
3. Ninguna tabla publicada contendrá datos personales; la prueba automática debe pasar antes de cada tag.
4. Esta declaración se revisa en cada entrega o cuando se integre una fuente nueva.

## 7. Referencias

- Reddit. Data API Terms, Developer Terms y Responsible Builder Policy (r/redditdev, 2025).
- Reddit actualizó su `robots.txt` para bloquear a todos los rastreadores (julio de 2024; The Register, Search Engine Land).
- Open-Meteo. Terms & Conditions y licencia CC BY 4.0 (open-meteo.com/en/terms).
- Runfola, D. et al. (2020). geoBoundaries: A global database of political administrative boundaries. *PLoS ONE* 15(4).
- Ley Federal de Protección de Datos Personales en Posesión de los Particulares, DOF 20-03-2025.
- Reglamento (UE) 2016/679 (GDPR), artículos 4(5), 5 y 17.
