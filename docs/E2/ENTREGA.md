# Ficha técnica · Entrega E2

**Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2 · TecNM Instituto Tecnológico de Colima**
**Entrega:** E2 · Fuente especializada, linaje y ética (20 % de la Unidad 4)
**Tag del repositorio:** `e2`
**Integrantes:** José Carlos García Chávez (22460289) · _completar_

---

## 1. Objetivo

Integrar al observatorio una **fuente geoespacial** con visualización cartográfica, hacer que **cada registro de Oro sea
rastreable** hasta su archivo y ubicación exacta en Bronce y su fecha de ingesta, y documentar la **declaración de
ética y legalidad**.

## 2. Cómo ejecutar

```bash
pip install -r requirements.txt
cp .env.example .env                              # PII_SALT secreto
python -m src.extraccion.extraer_fuentes_geo      # solo para un lote nuevo (Bronce es inmutable)
python -m src.pipeline                            # Bronce -> Plata -> Oro + linaje + mapas (≈ 6 s)
python -m pytest -q                               # 22 pruebas (E1 + E2)
python -m src.linaje <id_linaje>                  # rastrear una fila de Oro hasta Bronce
```

## 3. Fuente especializada integrada: geoespacial

| Componente | Detalle |
|---|---|
| Límites municipales | **geoBoundaries gbOpen MEX ADM2** (origen: World Bank, municipios de México 2012), CC BY 4.0. Se eligió porque el portal del INEGI no era accesible desde el entorno de trabajo; cumple el mismo papel que la capa municipal del Marco Geoestadístico. 2,457 municipios; se seleccionan los **40** de las cuatro zonas metropolitanas |
| Clima municipal | **Open-Meteo Historical Weather API**: una sola solicitud multi-punto con el punto representativo de cada municipio (oct-nov 2026), resumida por mes |
| Procesamiento espacial (GeoPandas) | Selección por nombre + caja envolvente (evita homónimos como Cuauhtémoc o Juárez), área en EPSG:6372, *point-in-polygon* del punto de consulta, distancia de la celda del reanálisis al municipio y detección de celdas compartidas |
| Puerta de calidad geo (Pandera) | Nombre de clima = nombre de límite, punto dentro del municipio, celda a ≤ 15 km, mes completo, tmax ≥ tmin y rangos físicos. Resultado: 80 de 80 válidos, 0 en cuarentena |
| Cartografía | `docs/E2/mapas/anomalia_tmax_2026-10.png` y `anomalia_tmax_2026-11.png` (coropletas por zona metro) y `clima_municipal_2026-11.html` (mapa interactivo con Folium) |

**Hallazgos:** el rango térmico entre municipios de una misma zona metro llega a **7.1 °C en la Ciudad de México**
(alcaldías del centro-oriente frente a Tlalpan, Milpa Alta y Cuajimalpa, en zona de montaña) y a **6.9 °C en
Monterrey** (Apodaca frente a Santa Catarina), contra **2.4-2.9 °C en Guadalajara**. En Colima, Coquimatlán es el
municipio más cálido (24 días de 30 °C o más por mes). Hablar del "clima de la ciudad" con una sola estación oculta
diferencias de hasta 7 °C.

## 4. Linaje y trazabilidad

```
Bronce (archivo inmutable + SHA-256 + fecha_ingesta)       data/bronze/_manifiesto_ingesta.json
   │  bronce_archivo + bronce_linea | daily[i] | features[i] | registros[i]
   ▼
Plata (cada fila conserva su referencia a Bronce)          bronce_archivo, bronce_linea, bronce_refs,
   │                                                        clima_bronce_*, fecha_ingesta, id_ejecucion
   ▼
Oro (cada fila tiene id_linaje)                            linaje_archivos_bronce, linaje_fecha_ingesta_min/max,
   │                                                        linaje_n_refs_bronce, id_ejecucion
   ▼
data/oro/linaje/linaje_oro.parquet                         1 fila por referencia: tabla_oro, id_linaje, clave_plata,
                                                           rol, bronce_archivo, bronce_ubicacion, fecha_ingesta, sha256
```

- **Manifiesto de ingesta** (`src/ingesta.py`): cada archivo de Bronce se registra con fuente, licencia, URL, fecha de
  ingesta, tamaño y SHA-256. Si un archivo cambia después de su ingesta, el pipeline se detiene.
- **Referencias por registro**: la API se referencia por número de línea del JSONL; el CSV por número de línea; el clima
  diario por posición en el arreglo `daily`; los límites por posición del *Feature*; el clima municipal por posición en
  `registros`. Si un post llegó por dos fuentes, se guardan ambas referencias.
- **`id_linaje`**: hash estable de la tabla y su clave (por ejemplo, ciudad + fecha). Se repite en cada ejecución, así
  que permite comparar lotes.
- **Rastreo** (`python -m src.linaje <id>`): devuelve cada referencia y el **contenido crudo exacto** en Bronce, con el
  usuario oculto. Ejemplo completo en [`docs/E2/reportes/ejemplo_rastreo.md`](reportes/ejemplo_rastreo.md).
- **Verificación automática** (`linaje.verificar()`, en cada ejecución): toda fila de las 5 tablas de Oro tiene linaje y
  toda huella coincide con el manifiesto.

**Cifras de la ejecución:** 9 archivos Bronce registrados · 380 filas de Oro en 5 tablas · 17,145 referencias de linaje.

| Tabla Oro | Filas | Clave |
|---|---|---|
| `actividad_clima_ciudad_dia` | 244 | ciudad, fecha |
| `actividad_clima_ciudad_semana` | 40 | ciudad, semana ISO |
| `clima_municipal_mes` | 80 | municipio (shapeID), mes |
| `clima_metro_mes` | 8 | zona metro, mes |
| `observatorio_ciudad_mes` | 8 | ciudad, mes: conversación en Reddit + clima intraurbano |

## 5. Declaración de ética y legalidad

[`docs/etica-datos.md`](../etica-datos.md): términos de uso de Reddit, Open-Meteo y geoBoundaries; análisis de
`robots.txt` (Reddit bloquea todo rastreo desde 2024 y `archive-api.open-meteo.com` prohíbe indexar, así que solo se
usan APIs documentadas); licencias CC BY 4.0 y atribuciones; nueve sesgos con su mitigación; y controles de privacidad
(hash con salt secreto, Oro sin datos personales verificado por prueba, umbral `baja_confianza` para celdas con menos
de 5 registros, procedimiento ARCO).

## 6. Pruebas (22)

E1 (11) + E2 (11): linaje completo e íntegro, columnas de linaje en las 5 tablas, rastreo hasta la línea cruda con el
`post_id` correcto, rastreo geo hasta el *Feature* y el registro de clima, detección de Bronce modificado, cuarentena
geo con motivo y ausencia de datos personales en Oro.

## 7. Lista de verificación

- [x] Fuente especializada geoespacial con GeoPandas y visualización cartográfica (estática e interactiva)
- [x] `docs/etica-datos.md`: términos, robots.txt, licencias, sesgos y privacidad
- [x] Cada registro de Oro es rastreable a Bronce y a su fecha de ingesta (verificado por prueba)
- [x] Ficha (`docs/E2/ENTREGA.md`) y relatoría (`docs/relatoria-E2.md`)
- [ ] Tag `e2` y registro del enlace en el formulario oficial

## 8. Limitaciones

Las fuentes de Reddit siguen siendo simuladas (ver §2 de la declaración de ética). El clima municipal se guardó en
Bronce como resumen mensual calculado en la extracción, no como serie diaria. Los límites municipales son de 2012.
