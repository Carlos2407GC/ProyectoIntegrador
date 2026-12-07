"""Pruebas de la E2 (linaje, integridad de Bronce, fuente geoespacial y privacidad):  python -m pytest -q"""
import json

import pandas as pd
import pytest

from src import config as C, geoespacial, ingesta, linaje

LIN = C.LINAJE / "linaje_oro.parquet"
pytestmark = pytest.mark.skipif(not LIN.exists(), reason="Ejecute primero: python -m src.pipeline")


def test_toda_fila_oro_tiene_linaje_y_bronce_integro():
    assert linaje.verificar() == []


@pytest.mark.parametrize("tabla", ["actividad_clima_ciudad_dia", "actividad_clima_ciudad_semana", "clima_municipal_mes",
                                   "clima_metro_mes", "observatorio_ciudad_mes"])
def test_columnas_de_linaje_en_oro(tabla):
    oro = pd.read_parquet(C.ORO / f"{tabla}.parquet")
    for c in ["id_linaje", "linaje_archivos_bronce", "linaje_fecha_ingesta_min", "linaje_fecha_ingesta_max", "id_ejecucion"]:
        assert oro[c].notna().all(), c
    assert oro["id_linaje"].is_unique


def test_rastreo_llega_al_registro_crudo_exacto():
    """Para una fila de Oro, cada referencia 'registro' apunta a una línea Bronce que contiene ese post_id."""
    oro = pd.read_parquet(C.ORO / "actividad_clima_ciudad_dia.parquet")
    r = linaje.rastrear(oro["id_linaje"].iloc[10])
    regs = r[r["rol"] == "registro"]
    assert len(regs) > 0
    assert all(pid in contenido for pid, contenido in zip(regs["clave_plata"], regs["contenido_bronce"]))
    assert r["fecha_ingesta"].str.match(r"\d{4}-\d{2}-\d{2}T").all()


def test_rastreo_geo_llega_al_feature_y_al_registro_de_clima():
    oro = pd.read_parquet(C.ORO / "clima_municipal_mes.parquet")
    fila = oro.iloc[0]
    r = linaje.rastrear(fila["id_linaje"])
    assert set(r["rol"]) == {"limite_municipal", "clima_mensual"}
    assert fila["shapeID"] in r.loc[r.rol == "limite_municipal", "contenido_bronce"].iloc[0]
    assert json.loads(r.loc[r.rol == "clima_mensual", "contenido_bronce"].iloc[0])["mes"] == fila["mes"]


def test_manifiesto_detecta_bronce_modificado(tmp_path, monkeypatch):
    archivo = tmp_path / "data" / "bronze" / "x.csv"
    archivo.parent.mkdir(parents=True)
    archivo.write_text("a,b\n1,2\n")
    monkeypatch.setattr(C, "RAIZ", tmp_path)
    monkeypatch.setattr(C, "MANIFIESTO", tmp_path / "man.json")
    monkeypatch.setattr(C, "FUENTES_BRONCE", {"data/bronze/x.csv": {"fuente": "t", "licencia": "t", "url": "t",
                                                                     "fecha_ingesta": "2026-12-07T00:00:00-06:00"}})
    ingesta.registrar_bronce()
    archivo.write_text("a,b\n1,3\n")                         # alguien edita el dato crudo
    with pytest.raises(RuntimeError, match="Integridad"):
        ingesta.registrar_bronce()


def test_puerta_geo_rechaza_punto_fuera_y_mes_incompleto():
    geo = geoespacial.integrar(geoespacial.cargar_municipios(), geoespacial.cargar_clima_municipal())
    from src import calidad
    malo = geo.drop(columns="geometry").copy()
    malo.loc[0, "punto_dentro_municipio"] = False
    malo.loc[1, "dias_con_dato"] = 12
    ok, q, rep = calidad.puerta_de_calidad(malo, geoespacial.esquema_geo, etapa="geo")
    assert len(q) == 2 and rep["conservacion_ok"]
    assert q["motivo_cuarentena"].str.contains("fuera del municipio|mes incompleto").all()


def test_oro_sin_datos_personales():
    prohibidas = {"autor", "autor_hash", "titulo", "texto", "post_id", "usuario"}
    for t in C.ORO.glob("*.parquet"):
        assert not prohibidas & set(pd.read_parquet(t).columns), t.name
