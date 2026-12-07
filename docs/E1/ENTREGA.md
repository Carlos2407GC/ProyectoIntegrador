# Ficha técnica · Entrega E1

**Proyecto Integrador · Ingeniería de Datos (ATD-2602) · Grupo LCS2 · TecNM Instituto Tecnológico de Colima**
**Entrega:** E1 · Pipelines de limpieza estadística y Puerta de Calidad (40 % de la Unidad 3)
**Tag del repositorio:** `e1`
**Integrantes:** José Carlos García Chávez (22460289) · _completar_

---

## 1. Objetivo

Automatizar el flujo **Bronce → Plata → Oro** para el caso *Conversación ciudadana en Reddit y clima diario en
cuatro ciudades de México*, con limpieza estadística justificada y una **Puerta de Calidad** que manda a
cuarentena, con motivo documentado, todo registro que no cumpla el contrato de datos.

## 2. Cómo ejecutar

```bash
pip install -r requirements.txt
cp .env.example .env                  # definir PII_SALT (no se versiona)
python -m src.pipeline                # Bronce -> Plata -> Oro (≈ 2 s)
python -m pytest -q                   # 11 pruebas
jupyter notebook docs/E1/limpieza.ipynb
```

## 3. Fuentes (capa Bronce)

| Id | Fuente | Formato | Registros | Periodo | Origen |
|---|---|---|---|---|---|
| A | API de Reddit (volcado PRAW) | JSONL anidado `{kind, data}` | 1,654 | 20-oct → 30-nov-2026 | **Simulada** |
| B | Export de la herramienta anterior | CSV, columnas en español | 1,606 | 1-oct → 10-nov-2026 | **Simulada** |
| C | Open-Meteo Archive API | JSON diario por ciudad | 244 ciudad-día | 1-oct → 30-nov-2026 | **Real** |

Las fuentes A y B se generan con `src/simulacion/generar_bronze_reddit.py` (semilla fija) porque, desde la
*Responsible Builder Policy* de Reddit (nov-2025), las credenciales nuevas requieren aprobación. El pipeline lee
solo los archivos de `data/bronze/`: al contar con la extracción real basta reemplazarlos.

## 4. Estructura entregada

```
src/
  config.py               rutas, catálogos, jerarquías y umbrales
  integracion.py          lectores por fuente, conversión de tipos y fusión con resolución de conflictos
  calidad.py              Puerta de Calidad (Pandera): esquema_entrada + contrato estricto de Plata
  limpieza.py             faltantes (diagnóstico + imputación), atípicos (IQR, Z robusto, Isolation Forest), ruido
  transformacion.py       Min-Max, Z-score, discretización, jerarquías, selección, muestreo y agregación
  pipeline.py             orquestador
  simulacion/             generador de las fuentes A y B
tests/test_e1.py          pruebas unitarias y de conservación de registros
data/bronze|plata|oro|cuarentena
docs/E1/limpieza.ipynb    cuaderno ejecutado con evidencia y justificación
docs/E1/reportes/         log de ejecución, resumen JSON, perfil y diagnóstico de faltantes, conflictos
```

## 5. Integración y resolución de conflictos

| Discrepancia | Resolución |
|---|---|
| Esquemas distintos (inglés vs español) | Mapeo explícito al esquema canónico |
| Fecha: epoch UTC vs texto `dd/mm/aaaa` local | Ambas a `datetime64` en hora de México; fechas imposibles → NaT → cuarentena |
| Votos `"1.2k"` / `"N/D"` | `votos_a_int` (k → ×1000; texto no numérico → NaN → cuarentena) |
| Ratio `"93%"` | `porcentaje_a_fraccion` |
| Subreddit `r/MexicoCity` | Sin prefijo y en minúsculas |
| Ciudad en texto libre (`CDMX`, `DF`, `Cd. de México`…) | Diccionario canónico; ante conflicto gana el subreddit |
| Mismo post en A y B (854 ids) | Gana la API y la captura más reciente; *coalesce* de campos vacíos |
| Autor (PII) | SHA-256 + salt desde `.env` |

Conflictos de valor detectados y resueltos: **832** (794 en `score`, 18 en `titulo`, 8 en `num_comentarios`,
8 en `upvote_ratio`, 4 en fecha). Detalle en `docs/E1/reportes/conflictos_integracion.csv`.

## 6. Puerta de Calidad (Pandera)

**Etapa de entrada** (`esquema_entrada`, validación *lazy*): 2,400 registros → **2,354 válidos** y **46 a
cuarentena** (`data/cuarentena/cuarentena_<run>.csv`). Se verifica `válidos + cuarentena = entrada`.

| Regla | Registros |
|---|---|
| `upvote_ratio` fuera de [0, 1] | 13 |
| `score` fuera de [0, 100000] (centinela 999999) | 7 |
| `score` nulo (`"N/D"` sin otra fuente) | 7 |
| `creado_local` nulo (fecha imposible, p. ej. 31/11) | 6 |
| `creado_local` fuera de la ventana (1970, 2027) | 5 |
| `post_id` nulo | 3 |
| `num_comentarios` negativo | 3 |
| `subreddit` fuera del alcance | 2 |
| `ciudad` nula | 1 |

Cada fila en cuarentena conserva todas sus columnas más `motivo_cuarentena` (todas las reglas violadas),
`etapa` y `fecha_cuarentena`.

**Contrato de Plata** (`esquema_plata`, `strict=True`): 43 columnas cerradas, tipos exactos y rangos. Si falla,
el pipeline se detiene y no escribe Plata.

## 7. Limpieza estadística

**Valores faltantes**

| Variable | % | Diagnóstico | Mecanismo | Tratamiento |
|---|---|---|---|---|
| `num_comentarios` | 1.4 | Dentro de la API, p > 0.2 contra score, ratio, longitud y ciudad; AUC 0.57 | MCAR | Mediana del subreddit + bandera |
| `upvote_ratio` | 4.7 | Depende de score y fuente (p < 0.001; AUC 0.98) | MAR | KNN (k = 7) + bandera |
| `texto` | 4.5 | No explicado por lo observado; la causa es el contenido (moderación) | MNAR | No se imputa; `texto_eliminado` |
| `autor_hash` | 2.5 | Cuentas borradas | Estructural | Nulo |
| `flair` | 15.2 | Campo opcional | Estructural | Nulo |

**Atípicos y ruido:** IQR sobre log(1+score) → 53; Z robusto (MAD, \|z\| > 3.5) sobre log(1+comentarios) → 39;
Isolation Forest (4 variables, contaminación 3 %) → 71; los tres coinciden en 34. Son posts virales legítimos: se
**marcan y conservan**, y se crea `score_winsor` (p1 = 2, p99 = 1,198) para modelado. Ruido: limpieza de texto
(entidades HTML, URLs, espacios, mayúsculas) y media móvil de 3 días en la temperatura.

**Normalización:** Min-Max (`longitud_titulo`, `temp_max_c`); Z-score sobre log1p (`score`, `num_comentarios`).

**Discretización y jerarquías:** hora → franja → periodo; fecha → día → tipo de día; fecha → semana ISO → mes;
ciudad → estado → región; temperatura → nivel (22/28/32 °C); lluvia → nivel (0.5/5/20 mm); score → popularidad
(cuantiles 50/85/98).

**Reducción:** selección por filtro (pares con ρ > 0.9: `score`–`score_winsor`, `score`–`num_comentarios`,
`temp_max_c`–`temp_max_suavizada`); muestreo estratificado 30 % por ciudad (707 filas); agregación a Oro
(2,354 posts → 244 filas ciudad-día, 10.4 %; y 40 filas ciudad-semana).

## 8. Salidas

| Capa | Archivo | Filas |
|---|---|---|
| Plata | `data/plata/posts_clima_plata.parquet` | 2,354 × 43 |
| Plata | `data/plata/muestra_estratificada_30pct.parquet` | 707 |
| Oro | `data/oro/actividad_clima_ciudad_dia.parquet` | 244 |
| Oro | `data/oro/actividad_clima_ciudad_semana.parquet` | 40 |
| Cuarentena | `data/cuarentena/cuarentena_<run>.csv` | 46 |

Primer hallazgo en Oro: el % de posts sobre clima se correlaciona con la lluvia del día (ρ de Spearman = 0.37)
y, en menor medida, con la temperatura máxima (ρ = 0.25).

## 9. Lista de verificación de la rúbrica

- [x] Diagnóstico MCAR/MAR/MNAR e imputación justificada
- [x] Atípicos y ruido con IQR, Z robusto e Isolation Forest
- [x] Normalización Min-Max y estandarización Z-score
- [x] Discretización y jerarquías conceptuales
- [x] Reducción: selección de variables, muestreo y agregación
- [x] Fusión de fuentes heterogéneas con resolución de esquema y tipos
- [x] Puerta de Calidad con Pandera y cuarentena con motivo (sin borrado silencioso, verificado por prueba)
- [x] Ficha técnica (`docs/E1/ENTREGA.md`) y relatoría (`docs/relatoria-E1.md`)
- [ ] Tag `e1` y registro del enlace en el formulario oficial
