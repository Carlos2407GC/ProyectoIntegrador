"""E2 · Visualización cartográfica (estática con Matplotlib e interactiva con Folium)."""
import folium
import matplotlib.pyplot as plt
import geopandas as gpd
import pandas as pd

from src import config as C

ORDEN = ["Colima", "Guadalajara", "Ciudad de México", "Monterrey"]
CORTO = {"La Magdalena Contreras": "Magdalena C.", "Cuajimalpa de Morelos": "Cuajimalpa", "Gustavo A. Madero": "GAM",
         "Venustiano Carranza": "V. Carranza", "Ixtlahuacán de los Membrillos": "Ixtlahuacán", "Tlajomulco de Zúñiga": "Tlajomulco",
         "San Pedro Tlaquepaque": "Tlaquepaque", "San Nicolás de los Garza": "San Nicolás", "San Pedro Garza García": "San Pedro",
         "General Escobedo": "Escobedo", "Acatlán de Juárez": "Acatlán"}


def _huella(df):
    import hashlib
    cols = ["shapeID", "mes", "temp_max_media_c", "anomalia_tmax_c", "lluvia_total_mm"]
    return hashlib.sha1(pd.util.hash_pandas_object(df[cols], index=False).values.tobytes()).hexdigest()[:16]


def _vigente(ruta, huella):
    """E3: el mapa solo se vuelve a dibujar si cambian los datos que representa."""
    marca = ruta.with_suffix(ruta.suffix + ".huella")
    if ruta.exists() and marca.exists() and marca.read_text() == huella:
        return True
    return False


def _marcar(ruta, huella):
    ruta.with_suffix(ruta.suffix + ".huella").write_text(huella)


def mapa_estatico(oro_mun, mes, ruta, columna="anomalia_tmax_c"):
    h = _huella(oro_mun[oro_mun["mes"] == mes])
    if _vigente(ruta, h):
        return "vigente"
    d = gpd.GeoDataFrame(oro_mun[oro_mun["mes"] == mes], geometry="geometry", crs=4326)
    fig, axs = plt.subplots(2, 2, figsize=(13, 11))
    lim = max(abs(d[columna].min()), abs(d[columna].max()))
    for ax, zona in zip(axs.ravel(), ORDEN):
        z = d[d["zona_metro"] == zona]
        z.plot(column=columna, cmap="RdBu_r", vmin=-lim, vmax=lim, edgecolor="white", linewidth=0.8, ax=ax)
        for _, r in z.iterrows():
            p = r.geometry.representative_point()
            ax.annotate(f"{CORTO.get(r.municipio, r.municipio)}\n{r.temp_max_media_c:.1f}°", (p.x, p.y), ha="center",
                        fontsize=6.5, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.65))
        ax.scatter(z["lon_consulta"], z["lat_consulta"], s=6, c="black", zorder=3)
        tm = z["tmax_metro_ponderada"].iloc[0]
        ax.set_title(f"{zona}  ·  Tmax media ponderada {tm:.1f} °C", fontsize=11)
        ax.set_axis_off()
    sm = plt.cm.ScalarMappable(cmap="RdBu_r", norm=plt.Normalize(-lim, lim))
    fig.colorbar(sm, ax=axs, shrink=0.5, label="Anomalía de temperatura máxima vs. su zona metro (°C)")
    fig.suptitle(f"Heterogeneidad térmica intraurbana · {mes}\n(punto negro = punto de consulta del reanálisis)", fontsize=13)
    fig.text(0.01, 0.01, "Límites: geoBoundaries MEX ADM2 (CC BY 4.0) · Clima: Open-Meteo (CC BY 4.0)", fontsize=7, color="#555")
    plt.savefig(ruta, dpi=160, bbox_inches="tight")
    plt.close(fig)
    _marcar(ruta, h)
    return "generado"


def mapa_interactivo(oro_mun, mes, ruta):
    h = _huella(oro_mun[oro_mun["mes"] == mes])
    if _vigente(ruta, h):
        return "vigente"
    d = gpd.GeoDataFrame(oro_mun[oro_mun["mes"] == mes], geometry="geometry", crs=4326)
    d = d[["municipio", "zona_metro", "temp_max_media_c", "anomalia_tmax_c", "lluvia_total_mm", "area_km2", "id_linaje", "geometry"]]
    m = folium.Map(location=[22.3, -101.5], zoom_start=5, tiles="OpenStreetMap")      # E3: CartoDB ahora exige API key
    folium.Choropleth(geo_data=d.__geo_interface__, data=d, columns=["municipio", "temp_max_media_c"],
                      key_on="feature.properties.municipio", fill_color="YlOrRd", fill_opacity=0.75, line_opacity=0.4,
                      legend_name=f"Temperatura máxima media {mes} (°C)").add_to(m)
    folium.GeoJson(d, style_function=lambda f: {"fillOpacity": 0, "weight": 0.5, "color": "#333"},
                   tooltip=folium.GeoJsonTooltip(["municipio", "zona_metro", "temp_max_media_c", "anomalia_tmax_c",
                                                  "lluvia_total_mm", "area_km2", "id_linaje"])).add_to(m)
    folium.map.Marker([14.6, -117], icon=folium.DivIcon(html="<div style='font-size:9px;width:300px'>geoBoundaries (CC BY 4.0) · Open-Meteo (CC BY 4.0)</div>")).add_to(m)
    m.save(ruta)
    _marcar(ruta, h)
    return "generado"
