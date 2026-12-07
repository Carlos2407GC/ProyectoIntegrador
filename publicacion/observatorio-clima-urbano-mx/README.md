# Observatorio de clima urbano en México · v1.0.0

Clima diario de 4 zonas metropolitanas y clima mensual de sus 40 municipios (octubre-noviembre de 2026), con la
heterogeneidad térmica intraurbana de cada zona. Licencia **CC BY 4.0**.
Ficha técnica completa (*Datasheet for Datasets*): `docs/E3/datasheet.md` en el repositorio.

| Archivo | Filas | Componente |
|---|---|---|
| `datos/clima_ciudad_dia` (.csv/.parquet) | 244 | real |
| `datos/clima_municipal_mes` (.csv/.parquet) | 80 | real |
| `datos/clima_metro_mes` (.csv/.parquet) | 8 | real |
| `datos/municipios_metro.geojson` | 40 | real |
| `sintetico/actividad_reddit_ciudad_dia` | 244 | **SINTÉTICO** |
| `sintetico/observatorio_ciudad_mes` | 8 | **SINTÉTICO** |

Diccionario: `diccionario_datos.csv` · Integridad: `SHA256SUMS.txt` · Cita: `CITATION.cff` · Licencia: `LICENSE.txt`
