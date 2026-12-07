"""
Observatorio de conversación ciudadana y clima urbano · demo en vivo (Demo Day).

    streamlit run app/observatorio.py

Lee exclusivamente las capas Oro y el linaje (no toca datos personales).
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from src import config as C, linaje  # noqa: E402

st.set_page_config(page_title="Observatorio clima urbano MX", page_icon="🌡️", layout="wide")


@st.cache_data
def cargar():
    oro = {p.stem: pd.read_parquet(p) for p in C.ORO.glob("*.parquet")}
    geo = gpd.read_parquet(C.PLATA / "municipios_clima_plata.parquet")
    resumen = json.loads((C.RAIZ / "docs" / "E1" / "reportes" / "resumen_ejecucion.json").read_text(encoding="utf-8"))
    return oro, geo, resumen


oro, geo, resumen = cargar()
obs, mun, met, dia = (oro["observatorio_ciudad_mes"], oro["clima_municipal_mes"], oro["clima_metro_mes"],
                      oro["actividad_clima_ciudad_dia"])

st.title("🌡️ Observatorio de conversación ciudadana y clima urbano")
st.caption("4 zonas metropolitanas · 40 municipios · oct-nov 2026 · Clima: Open-Meteo (CC BY 4.0) · Límites: geoBoundaries "
           "(CC BY 4.0) · ⚠️ Los indicadores de Reddit son **sintéticos** (demostración del pipeline)")

c = st.columns(5)
c[0].metric("Registros Bronce", f"{resumen['bronce']['api'] + resumen['bronce']['legacy_csv']:,}")
c[1].metric("Posts válidos (Plata)", f"{resumen['plata']['filas']:,}")
c[2].metric("En cuarentena", resumen["puerta_calidad"]["cuarentena"])
c[3].metric("Referencias de linaje", f"{resumen['linaje']['referencias']:,}")
c[4].metric("Tiempo de ejecución", f"{resumen['duracion_s']} s")

with st.sidebar:
    st.header("Filtros")
    zona = st.selectbox("Zona metropolitana", ["Ciudad de México", "Monterrey", "Guadalajara", "Colima"])
    mes = st.radio("Mes", ["2026-10", "2026-11"], horizontal=True)

t1, t2, t3, t4 = st.tabs(["🗺️ Clima intraurbano", "💬 Conversación vs clima", "🔎 Linaje", "🛡️ Calidad"])

with t1:
    g = geo[(geo.zona_metro == zona) & (geo.mes == mes)].merge(
        mun[["shapeID", "mes", "anomalia_tmax_c", "id_linaje"]], on=["shapeID", "mes"])
    izq, der = st.columns([3, 2])
    with izq:
        fig, ax = plt.subplots(figsize=(7, 6))
        lim = max(abs(g.anomalia_tmax_c).max(), 0.5)
        g.plot(column="anomalia_tmax_c", cmap="RdBu_r", vmin=-lim, vmax=lim, edgecolor="white", legend=True, ax=ax,
               legend_kwds={"label": "Anomalía vs. zona metro (°C)", "shrink": 0.6})
        for _, r in g.iterrows():
            p = r.geometry.representative_point()
            ax.annotate(f"{r.municipio}\n{r.temp_max_media_c:.1f}°", (p.x, p.y), ha="center", fontsize=6,
                        bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.6))
        ax.set_axis_off()
        st.pyplot(fig)
    with der:
        m = met[(met.zona_metro == zona) & (met.mes == mes)].iloc[0]
        st.metric("Rango térmico intraurbano", f"{m.rango_termico_intraurbano_c:.1f} °C")
        st.metric("Municipio más cálido", m.municipio_mas_calido)
        st.metric("Tmax media ponderada por área", f"{m.tmax_ponderada_c:.1f} °C")
        st.dataframe(g[["municipio", "temp_max_media_c", "anomalia_tmax_c", "lluvia_total_mm", "dias_calor_30c"]]
                     .sort_values("temp_max_media_c", ascending=False), hide_index=True, use_container_width=True)

with t2:
    d = dia[dia.ciudad == zona].sort_values("fecha")
    fig, ax1 = plt.subplots(figsize=(11, 3.6))
    ax1.bar(d.fecha, d.lluvia_mm, color="#93c5fd", label="Lluvia (mm)")
    ax2 = ax1.twinx()
    ax2.plot(d.fecha, d.pct_posts_clima, color="#dc2626", marker="o", ms=3, label="% posts sobre clima (sintético)")
    ax1.set_ylabel("mm"); ax2.set_ylabel("% posts")
    fig.legend(loc="upper left", fontsize=8)
    st.pyplot(fig)
    st.dataframe(obs[["ciudad", "mes", "n_posts", "pct_posts_clima", "tmax_ponderada_c", "rango_termico_intraurbano_c",
                      "municipio_mas_calido", "baja_confianza"]], hide_index=True, use_container_width=True)

with t3:
    st.write("Cada fila de Oro es rastreable hasta el archivo y la línea exacta en Bronce, con su fecha de ingesta.")
    tabla = st.selectbox("Tabla Oro", ["clima_municipal_mes", "actividad_clima_ciudad_dia", "observatorio_ciudad_mes"])
    t = oro[tabla]
    opciones = t["id_linaje"].tolist()
    etiqueta = {i: " · ".join(str(v) for v in fila) for i, fila in
                zip(t["id_linaje"], t[[c_ for c_ in ["municipio", "ciudad", "fecha", "mes"] if c_ in t]].values)}
    elegido = st.selectbox("Fila", opciones, format_func=lambda i: f"{etiqueta[i]}  ({i})")
    r = linaje.rastrear(elegido, maximo=12)
    st.dataframe(r[["clave_plata", "rol", "bronce_archivo", "bronce_ubicacion", "fecha_ingesta", "contenido_bronce"]],
                 hide_index=True, use_container_width=True)
    st.caption("El usuario de Reddit se muestra como [oculto]; el dato crudo solo vive en Bronce.")

with t4:
    q = pd.read_csv(C.CUARENTENA / "cuarentena_ultima.csv")
    st.subheader(f"Cuarentena: {len(q)} registros con motivo documentado")
    st.dataframe(q[["post_id", "fuente", "motivo_cuarentena"]], hide_index=True, use_container_width=True)
    st.subheader("Reglas violadas")
    st.bar_chart(pd.Series(resumen["puerta_calidad"]["fallos_por_regla"]))
