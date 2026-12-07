"""Configuración central del pipeline E1 (rutas, catálogos y umbrales)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATA = RAIZ / "data"
BRONZE = DATA / "bronze"
PLATA = DATA / "plata"
ORO = DATA / "oro"
CUARENTENA = DATA / "cuarentena"
REPORTES = RAIZ / "docs" / "E1" / "reportes"
TZ = "America/Mexico_City"

# Ventana de estudio (hora local)
FECHA_MIN, FECHA_MAX = "2026-10-01", "2026-11-30"

# Catálogo canónico de comunidades -> ciudad
SUBREDDITS = {"colima": "Colima", "guadalajara": "Guadalajara", "mexicocity": "Ciudad de México", "monterrey": "Monterrey"}

# Resolución de conflictos de nombres de ciudad (texto libre de la fuente legacy)
CIUDAD_CANON = {
    "cdmx": "Ciudad de México", "ciudad de mexico": "Ciudad de México", "cd. de mexico": "Ciudad de México",
    "df": "Ciudad de México", "gdl": "Guadalajara", "guadalajara": "Guadalajara", "guadalajara, jal.": "Guadalajara",
    "mty": "Monterrey", "monterrey": "Monterrey", "monterrey n.l.": "Monterrey", "colima": "Colima",
    "colima, col.": "Colima",
}

# Jerarquía conceptual geográfica: ciudad -> estado -> región
JERARQUIA_GEO = {
    "Colima": ("Colima", "Occidente"), "Guadalajara": ("Jalisco", "Occidente"),
    "Ciudad de México": ("Ciudad de México", "Centro"), "Monterrey": ("Nuevo León", "Noreste"),
}

# Prioridad de fuentes cuando un mismo post llega por ambas (mayor = gana)
PRIORIDAD_FUENTE = {"api": 2, "legacy_csv": 1}

# Palabras clave para marcar posts sobre clima
REGEX_CLIMA = r"calor|°c|lluvia|llovi|tormenta|inund|fr[ií]o|frente fr|apag[oó]n"

SALT_ENV = "PII_SALT"          # el salt de seudonimización del autor vive en .env (Sesión 52)
SEMILLA = 2602

# ---------------------------------------------------------------- E2: linaje y fuente geoespacial
MANIFIESTO = BRONZE / "_manifiesto_ingesta.json"
LINAJE = ORO / "linaje"
GEO_MUNICIPIOS = BRONZE / "geo" / "geoBoundaries-MEX-ADM2_simplified.geojson"
GEO_METADATOS = BRONZE / "geo" / "geoBoundaries-MEX-ADM2-metaData.json"
CLIMA_MUNICIPAL = BRONZE / "clima_municipal" / "openmeteo_municipios_mensual_2026-10_2026-11.json"
CRS_METRICO = "EPSG:6372"          # Mexico ITRF2008 / LCC (áreas y distancias en metros)
UMBRAL_K_MIN = 5                   # celdas de Oro con menos de 5 registros se marcan baja_confianza

# Catálogo de fuentes de la capa Bronce (procedencia y licencia)
FUENTES_BRONCE = {
    "data/bronze/reddit/reddit_api_posts.jsonl": {
        "fuente": "Reddit Data API (volcado PRAW) · SIMULADO", "licencia": "Reddit Data API Terms",
        "url": "https://oauth.reddit.com", "fecha_ingesta": "2026-12-07T00:49:40-06:00"},
    "data/bronze/reddit/reddit_export_legacy.csv": {
        "fuente": "Export herramienta anterior · SIMULADO", "licencia": "Reddit Data API Terms",
        "url": "n/a", "fecha_ingesta": "2026-12-07T00:49:40-06:00"},
    **{f"data/bronze/clima/openmeteo_{c}_2026-10_2026-11.json": {
        "fuente": "Open-Meteo Historical Weather API", "licencia": "CC BY 4.0",
        "url": "https://archive-api.open-meteo.com/v1/archive", "fecha_ingesta": "2026-12-07T00:44:10-06:00"}
       for c in ["colima", "guadalajara", "ciudad_de_mexico", "monterrey"]},
    "data/bronze/geo/geoBoundaries-MEX-ADM2_simplified.geojson": {
        "fuente": "geoBoundaries gbOpen MEX ADM2 (World Bank, municipios 2012)", "licencia": "CC BY 4.0",
        "url": "https://github.com/wmgeolab/geoBoundaries", "fecha_ingesta": "2026-12-07T01:02:51-06:00"},
    "data/bronze/geo/geoBoundaries-MEX-ADM2-metaData.json": {
        "fuente": "geoBoundaries (metadatos)", "licencia": "CC BY 4.0",
        "url": "https://github.com/wmgeolab/geoBoundaries", "fecha_ingesta": "2026-12-07T01:02:51-06:00"},
    "data/bronze/clima_municipal/openmeteo_municipios_mensual_2026-10_2026-11.json": {
        "fuente": "Open-Meteo Historical Weather API (40 municipios)", "licencia": "CC BY 4.0",
        "url": "https://archive-api.open-meteo.com/v1/archive", "fecha_ingesta": "2026-12-07T01:03:38-06:00"},
}

# Zonas metropolitanas (municipios por nombre, tal como aparecen en geoBoundaries)
ZONAS_METRO = {
    "Colima": ["Colima", "Villa de Álvarez", "Comala", "Coquimatlán", "Cuauhtémoc"],
    "Guadalajara": ["Guadalajara", "Zapopan", "San Pedro Tlaquepaque", "Tonalá", "Tlajomulco de Zúñiga", "El Salto",
                    "Juanacatlán", "Ixtlahuacán de los Membrillos", "Zapotlanejo", "Acatlán de Juárez"],
    "Ciudad de México": ["Álvaro Obregón", "Azcapotzalco", "Benito Juárez", "Coyoacán", "Cuajimalpa de Morelos",
                         "Cuauhtémoc", "Gustavo A. Madero", "Iztacalco", "Iztapalapa", "La Magdalena Contreras",
                         "Miguel Hidalgo", "Milpa Alta", "Tláhuac", "Tlalpan", "Venustiano Carranza", "Xochimilco"],
    "Monterrey": ["Monterrey", "Guadalupe", "San Nicolás de los Garza", "Apodaca", "General Escobedo", "Santa Catarina",
                  "San Pedro Garza García", "Juárez", "García"],
}
# Caja envolvente por zona (desambigua homónimos como Cuauhtémoc o Juárez en otros estados)
CAJAS_METRO = {"Colima": (-104.0, 18.9, -103.4, 19.6), "Guadalajara": (-103.8, 20.2, -102.9, 21.1),
               "Ciudad de México": (-99.4, 19.0, -98.9, 19.6), "Monterrey": (-100.7, 25.4, -99.9, 26.0)}
