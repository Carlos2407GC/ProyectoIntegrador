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
