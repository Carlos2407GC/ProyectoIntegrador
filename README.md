# Proyecto Integrador · Ingeniería de Datos (ATD-2602)

**Grupo LCS2 · TecNM Instituto Tecnológico de Colima**

Caso de estudio: conversación ciudadana en Reddit y clima diario en Colima, Guadalajara, Ciudad de México y Monterrey,
procesados con una arquitectura de medallón **Bronce → Plata → Oro**.

## Entregas

| Entrega | Tag | Documentación |
|---|---|---|
| E1 · Limpieza estadística y Puerta de Calidad | `e1` | [Ficha técnica](docs/E1/ENTREGA.md) · [Relatoría](docs/relatoria-E1.md) · [Cuaderno](docs/E1/limpieza.ipynb) |
| E2 · Fuente geoespacial, linaje y ética | `e2` | [Ficha técnica](docs/E2/ENTREGA.md) · [Relatoría](docs/relatoria-E2.md) · [Ética y legalidad](docs/etica-datos.md) · [Mapas](docs/E2/mapas/) · [Rastreo](docs/E2/reportes/ejemplo_rastreo.md) |
| E3 · Optimización medida y dataset publicado | `e3` | [Ficha técnica](docs/E3/ENTREGA.md) · [Relatoría](docs/relatoria-E3.md) · [Optimización](docs/E3/optimizacion.md) · [Datasheet](docs/E3/datasheet.md) · [Dataset](publicacion/observatorio-clima-urbano-mx/) |
| E4 · Cierre y Demo Day | `e4` | [Reporte técnico final (PDF)](docs/reporte-final.pdf) · [Guion del pitch](docs/E4/pitch.md) · Tablero: `streamlit run app/observatorio.py` |

## Ejecución rápida

```bash
pip install -r requirements.txt
cp .env.example .env          # definir PII_SALT (no se versiona)
python -m src.pipeline        # Bronce -> Plata -> Oro + linaje + mapas
python -m pytest -q           # 27 pruebas
python -m src.linaje <id>     # rastrear una fila de Oro hasta Bronce
```

## Estructura

```
src/            código del pipeline (integración, calidad, limpieza, transformación)
data/bronze     fuentes crudas inmutables + _manifiesto_ingesta.json (SHA-256, fecha de ingesta)
data/plata      registros limpios y validados
data/oro        tablas analíticas con id_linaje; data/oro/linaje/ con el detalle Oro -> Bronce
data/cuarentena registros rechazados con motivo
docs/           fichas de entrega, relatorías y reportes
tests/          pruebas automáticas
```

## Atribuciones

Datos meteorológicos: [Open-Meteo.com](https://open-meteo.com) (CC BY 4.0). Límites municipales: geoBoundaries
(Runfola et al., 2020; origen World Bank), CC BY 4.0. Los datos de Reddit de este repositorio son **simulados**
(ver [docs/etica-datos.md](docs/etica-datos.md)).
