# Datasheet · Observatorio de clima urbano en México (v1.0.0)

Ficha técnica según *Datasheets for Datasets* (Gebru et al., 2021).
**Licencia:** CC BY 4.0 · **Ubicación:** `publicacion/observatorio-clima-urbano-mx/` y adjunto
`observatorio-clima-urbano-mx-v1.0.0.zip` del Release `e3` del repositorio
https://github.com/Carlos2407GC/ProyectoIntegrador · **Contacto:** equipo del Proyecto Integrador ATD-2602, Grupo LCS2,
TecNM Instituto Tecnológico de Colima (vía *Issues* del repositorio).

---

## 1. Motivación

**¿Para qué se creó?** Para estudiar la heterogeneidad térmica dentro de las zonas metropolitanas mexicanas y su
posible relación con la conversación ciudadana sobre el clima. Los análisis urbanos suelen usar una sola estación por
ciudad; este dataset muestra que dentro de una misma zona metro la temperatura máxima media puede variar hasta 7 °C
entre municipios.

**¿Quién lo creó y con qué financiamiento?** Estudiantes de Ingeniería de Datos (ATD-2602) del TecNM Instituto
Tecnológico de Colima, como parte del Proyecto Integrador. Sin financiamiento externo.

## 2. Composición

**¿Qué representan las instancias?**

| Archivo | Instancia | Filas | Origen |
|---|---|---|---|
| `datos/clima_ciudad_dia` | ciudad × día | 244 (4 ciudades × 61 días) | **Real** (Open-Meteo) |
| `datos/clima_municipal_mes` | municipio × mes | 80 (40 municipios × 2 meses) | **Real** (Open-Meteo + geoBoundaries) |
| `datos/clima_metro_mes` | zona metro × mes | 8 | **Real** (derivado) |
| `datos/municipios_metro.geojson` | polígono municipal | 40 | **Real** (geoBoundaries 2012) |
| `sintetico/actividad_reddit_ciudad_dia` | ciudad × día | 244 | **Sintético** |
| `sintetico/observatorio_ciudad_mes` | ciudad × mes | 8 | **Sintético** (conversación) + real (clima) |

**Cobertura.** Del 1 de octubre al 30 de noviembre de 2026. Zonas metropolitanas: Colima (5 municipios), Guadalajara
(10), Ciudad de México (16 alcaldías) y Monterrey (9). No es una muestra: incluye todos los municipios de la definición
usada, pero esa definición es del equipo y no la delimitación oficial de zonas metropolitanas vigente.

**Variables.** Entre 10 y 21 columnas por archivo, documentadas una por una en `diccionario_datos.csv` (tipo, nulos y
descripción). Las principales: temperatura máxima, mínima y suavizada, lluvia, viento, días de 30 °C o más, área
municipal, anomalía térmica respecto a la zona metro, rango térmico intraurbano y, en el componente sintético,
porcentaje de posts sobre clima.

**¿Hay etiquetas?** Discretizaciones derivadas (nivel de temperatura y de lluvia, rango relativo), con sus umbrales
documentados en el diccionario.

**Datos faltantes.** Ninguno en el componente real (61 días completos por ciudad; `dias_con_dato` = 31 y 30).

**Relaciones entre instancias.** `shapeID` une `clima_municipal_mes` con `municipios_metro.geojson`; `zona_metro` y
`mes` unen con `clima_metro_mes`; `ciudad` y `fecha` unen el clima diario con el componente sintético. Cada fila
derivada del pipeline trae `id_linaje`, rastreable hasta su archivo crudo en el repositorio.

**Errores, ruido y redundancia conocidos.**
- El clima proviene de un reanálisis con resolución de algunos kilómetros, no de estaciones: 16 de 80 registros
  municipio-mes comparten celda con un municipio vecino (`celda_compartida = True`), y en ellos la diferencia entre
  vecinos se debe a la elevación del punto y no a una medición independiente.
- El clima municipal corresponde a un solo punto representativo por municipio, sin ponderar por población.
- Los límites municipales son de 2012.

**¿Es autocontenido?** Sí. No depende de recursos externos; las fuentes originales están citadas.

**¿Contiene datos confidenciales o personales?** No. El componente real es meteorológico y administrativo. El
sintético solo contiene conteos agregados por ciudad y día (sin textos, usuarios ni identificadores de posts). Las
celdas con menos de 5 posts se marcan `baja_confianza`.

**¿Identifica subpoblaciones o personas?** No.

## 3. Proceso de recolección

**¿Cómo se obtuvo?**
- **Clima diario por ciudad:** Open-Meteo Historical Weather API, una solicitud por ciudad (coordenadas del centro
  urbano), variables `temperature_2m_max/min`, `precipitation_sum` y `windspeed_10m_max`, zona horaria
  America/Mexico_City. Extraído el 7 de diciembre de 2026.
- **Clima municipal:** Open-Meteo, una sola solicitud multi-punto con el punto representativo (dentro del polígono) de
  cada uno de los 40 municipios, resumida por mes en el momento de la extracción. Extraído el 7 de diciembre de 2026 a
  las 07:03 UTC; la URL exacta está en el archivo Bronce.
- **Límites:** archivo `geoBoundaries-MEX-ADM2_simplified.geojson` (gbOpen; origen World Bank, 2012), descargado del
  repositorio oficial de geoBoundaries.
- **Componente sintético:** generado con `src/simulacion/generar_bronze_reddit.py` (semilla 2602). La probabilidad de
  que un post trate del clima depende del clima diario **real**, así que la señal es plausible pero los posts no existen.

**Mecanismo de muestreo.** Censo de los municipios definidos y de todos los días del periodo; no hay muestreo.

**Consentimiento y ética.** No intervienen personas en el componente real. Para el componente social, el proyecto se
compromete a usar solo la API oficial de Reddit con credenciales aprobadas (ver `docs/etica-datos.md`); mientras no
existan, se usan datos sintéticos declarados como tales.

**Volumen de solicitudes.** 5 llamadas a Open-Meteo en total, muy por debajo del límite gratuito no comercial.

## 4. Preprocesamiento, limpieza y etiquetado

Pipeline `src/pipeline.py`, arquitectura Bronce → Plata → Oro:
1. **Integridad:** cada archivo crudo se registra con SHA-256 y fecha de ingesta; si cambia, el proceso se detiene.
2. **Integración espacial:** selección de municipios por nombre y caja envolvente, área en EPSG:6372, verificación
   *point-in-polygon* del punto consultado y distancia a la celda del reanálisis.
3. **Puerta de calidad (Pandera):** rangos físicos, `tmax ≥ tmin`, mes completo, punto dentro del municipio y celda a
   15 km o menos. Resultado: 80 de 80 registros válidos.
4. **Derivados:** suavizado de 3 días, anomalía respecto a la media ponderada por área de la zona metro, rango
   intraurbano y discretizaciones.
5. **Componente sintético:** limpieza estadística de E1 (diagnóstico MCAR/MAR/MNAR, imputación, atípicos) y
   agregación por ciudad-día.

**¿Se conservan los datos crudos?** Sí, en `data/bronze/` del repositorio, con su manifiesto de ingesta.
**¿El código está disponible?** Sí, en `src/` (Python 3; dependencias en `requirements.txt`).

## 5. Usos

**Recomendados**
- Enseñanza de ingeniería y análisis de datos geoespaciales (uniones espaciales, coropletas, linaje).
- Exploración de la heterogeneidad térmica intraurbana y de la diferencia entre "clima de la ciudad" y clima municipal.
- Pruebas de pipelines y de métodos de visualización con datos reales pequeños y bien documentados.
- Con el componente sintético: demostrar técnicas de limpieza, integración y trazabilidad.

**No recomendados**
- **Cualquier conclusión sobre la conversación real en Reddit o sobre la población** a partir de `sintetico/`.
- Decisiones operativas de protección civil, salud o alertas de calor: no son mediciones de estación y cubren solo dos meses.
- Comparar alcaldías vecinas que comparten celda (`celda_compartida = True`) como si fueran mediciones independientes.
- Inferir tendencias climáticas o de cambio climático: la ventana es de 61 días.
- Usarlo como límite administrativo oficial (los polígonos son de 2012).

**¿Hay riesgos para personas o grupos?** Bajos: no hay datos personales. El riesgo principal es la mala
interpretación del componente sintético, que se mitiga separándolo en otra carpeta, con advertencia propia y etiqueta
SINTÉTICO en el diccionario.

## 6. Distribución

- **Formato:** CSV (UTF-8) y Parquet por tabla, GeoJSON para polígonos, más `diccionario_datos.csv`, `LICENSE.txt`,
  `CITATION.cff` y `SHA256SUMS.txt`.
- **Medio:** carpeta `publicacion/` del repositorio público y archivo .zip adjunto al Release `e3`.
- **Licencia:** CC BY 4.0, compatible con las licencias de las fuentes (Open-Meteo y geoBoundaries, ambas CC BY 4.0).
  Atribución requerida a este proyecto, a Open-Meteo y a geoBoundaries.
- **Restricciones de terceros:** ninguna adicional para el componente real.

## 7. Mantenimiento

- **Responsable:** equipo del Proyecto Integrador; errores y preguntas vía *Issues* de GitHub.
- **Versionado:** semántico. Una corrección de datos sube la versión de parche; nuevas zonas, meses o variables suben
  la versión menor. Cada versión publica sus sumas SHA-256.
- **Actualizaciones previstas:** sustituir el componente sintético por datos reales de la API de Reddit cuando se
  aprueben las credenciales (versión 2.0.0, con una nueva revisión de privacidad), y actualizar los límites al Marco
  Geoestadístico vigente del INEGI.
- **Retiro:** si una fuente cambia su licencia, se publicará una nota en el README y se retirará la versión afectada.

## Referencias

- Gebru, T. et al. (2021). Datasheets for Datasets. *Communications of the ACM*, 64(12), 86-92.
- Open-Meteo. Historical Weather API y términos de uso (CC BY 4.0).
- Runfola, D. et al. (2020). geoBoundaries: A global database of political administrative boundaries. *PLoS ONE*, 15(4).
