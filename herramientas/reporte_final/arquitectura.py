"""Dibuja docs/E4/arquitectura.png."""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
fig, ax = plt.subplots(figsize=(13, 5.2)); ax.axis("off"); ax.set_xlim(0, 13); ax.set_ylim(0, 5.2)
def caja(x, y, w, h, titulo, texto, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.12", fc=color, ec="#1f2937", lw=1.1))
    ax.text(x + w / 2, y + h - 0.28, titulo, ha="center", va="center", fontsize=11, fontweight="bold", color="#111827")
    ax.text(x + w / 2, y + (h - 0.45) / 2, texto, ha="center", va="center", fontsize=8.2, color="#1f2937", linespacing=1.45)
def flecha(x0, y0, x1, y1, t=""):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color="#374151", lw=1.4))
    if t: ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 0.15, t, ha="center", fontsize=7.5, color="#374151")
caja(0.1, 3.55, 2.3, 1.5, "Fuentes", "Reddit Data API (OAuth)\nOpen-Meteo (REST)\ngeoBoundaries (GeoJSON)", "#e0f2fe")
caja(2.9, 3.55, 2.5, 1.5, "Bronce", "archivos crudos inmutables\nmanifiesto SHA-256\nfecha de ingesta", "#fde68a")
caja(5.9, 3.55, 2.5, 1.5, "Integración", "esquema canónico · tipos\nconflictos · respaldo por campo\nseudonimización SHA-256+salt", "#fed7aa")
caja(8.9, 3.55, 2.0, 1.5, "Puerta de\ncalidad", "\nPandera (lazy)\nreglas de rango", "#fecaca")
caja(8.9, 1.55, 2.0, 1.3, "Cuarentena", "registro + motivo\nnunca se borra", "#fca5a5")
caja(5.9, 1.3, 2.5, 1.65, "Plata", "limpieza estadística\nMCAR/MAR/MNAR · atípicos\nnormalización · jerarquías\ncontrato estricto", "#d9f99d")
caja(2.9, 1.3, 2.5, 1.65, "Oro", "5 tablas analíticas\nid_linaje por fila\nsin datos personales", "#bbf7d0")
caja(0.1, 1.3, 2.3, 1.65, "Consumo", "tablero Streamlit\nmapas · dataset CC BY 4.0\ndatasheet", "#c7d2fe")
caja(2.9, 0.05, 5.5, 0.9, "Linaje Oro → Plata → Bronce", "linaje_oro.parquet · rastrear(id) · verificar()", "#e9d5ff")
flecha(2.4, 4.3, 2.9, 4.3); flecha(5.4, 4.3, 5.9, 4.3); flecha(8.4, 4.3, 8.9, 4.3)
flecha(9.9, 3.55, 9.9, 2.85); ax.text(10.35, 3.2, "inválidos", fontsize=7.5, color="#374151"); flecha(8.9, 3.75, 8.4, 2.6, "válidos")
flecha(5.9, 2.1, 5.4, 2.1); flecha(2.9, 2.1, 2.4, 2.1)
flecha(4.15, 1.3, 4.15, 0.95); flecha(7.15, 1.3, 7.15, 0.95)
ax.text(11.15, 4.3, "Pruebas: 27\nRe-ejecución: 2.2 s\nGeo: 40 municipios", fontsize=8.5, color="#374151", va="center")
plt.savefig("docs/E4/arquitectura.png", dpi=170, bbox_inches="tight"); print("ok")
