# Proyecto Integrador · Ingeniería de Datos (ATD-2602)

**Grupo LCS2 · TecNM Instituto Tecnológico de Colima**

Caso de estudio: conversación ciudadana en Reddit y clima diario en Colima, Guadalajara, Ciudad de México y Monterrey,
procesados con una arquitectura de medallón **Bronce → Plata → Oro**.

## Entregas

| Entrega | Tag | Documentación |
|---|---|---|
| E1 · Limpieza estadística y Puerta de Calidad | `e1` | [Ficha técnica](docs/E1/ENTREGA.md) · [Relatoría](docs/relatoria-E1.md) · [Cuaderno](docs/E1/limpieza.ipynb) |

## Ejecución rápida

```bash
pip install -r requirements.txt
cp .env.example .env          # definir PII_SALT (no se versiona)
python -m src.pipeline        # Bronce -> Plata -> Oro
python -m pytest -q
```

## Estructura

```
src/            código del pipeline (integración, calidad, limpieza, transformación)
data/bronze     fuentes crudas (Reddit API JSONL, export CSV, Open-Meteo)
data/plata      registros limpios y validados
data/oro        agregados ciudad-día y ciudad-semana
data/cuarentena registros rechazados con motivo
docs/           fichas de entrega, relatorías y reportes
tests/          pruebas automáticas
```
