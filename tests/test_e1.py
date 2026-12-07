"""Pruebas de la E1:  python -m pytest -q"""
import numpy as np
import pandas as pd
import pytest

from src import calidad, config as C, integracion as I


@pytest.mark.parametrize("entrada,esperado", [("1.2k", 1200), ("345", 345), ("2,300", 2300)])
def test_votos_a_int(entrada, esperado):
    assert I.votos_a_int(entrada) == esperado


@pytest.mark.parametrize("entrada", ["N/D", "", None, "abc"])
def test_votos_invalidos_son_nan(entrada):
    assert np.isnan(I.votos_a_int(entrada))


def test_porcentaje_y_ciudad():
    assert I.porcentaje_a_fraccion("93%") == pytest.approx(0.93)
    for v in ["CDMX", "Cd. de México", "DF", "CIUDAD DE MEXICO"]:
        assert I.normalizar_ciudad(v) == "Ciudad de México"
    assert I.normalizar_subreddit("r/MexicoCity") == "mexicocity"


def _fila(**cambios):
    base = {"post_id": "1q0abcd", "subreddit": "colima", "ciudad": "Colima",
            "creado_local": pd.Timestamp("2026-10-15 12:00"), "titulo": "Hace calor", "score": 10.0,
            "upvote_ratio": 0.9, "num_comentarios": 3.0}
    base.update(cambios)
    return base


def test_puerta_envia_a_cuarentena_con_motivo_y_no_pierde_registros():
    df = pd.DataFrame([
        _fila(),
        _fila(post_id="1q0abce", upvote_ratio=1.7),                                  # rango
        _fila(post_id="1q0abcf", creado_local=pd.Timestamp("2027-01-15")),          # fuera de ventana
        _fila(post_id="1q0abd0", subreddit="mexico_memes", ciudad=np.nan),          # alcance + nulo
        _fila(post_id=None),                                                         # id nulo
    ])
    validos, cuarentena, rep = calidad.puerta_de_calidad(df)
    assert len(validos) == 1 and len(cuarentena) == 4
    assert rep["conservacion_ok"]
    assert cuarentena["motivo_cuarentena"].str.len().gt(0).all()
    assert "upvote_ratio" in cuarentena.loc[cuarentena.post_id == "1q0abce", "motivo_cuarentena"].iloc[0]
    # una fila con dos violaciones conserva ambos motivos
    assert cuarentena.loc[cuarentena.post_id == "1q0abd0", "motivo_cuarentena"].iloc[0].count(";") >= 1


def test_plata_cumple_contrato_y_no_tiene_pii():
    ruta = C.PLATA / "posts_clima_plata.parquet"
    if not ruta.exists():
        pytest.skip("Ejecute primero: python -m src.pipeline")
    plata = pd.read_parquet(ruta)
    calidad.validar_contrato_plata(plata)
    assert "autor" not in plata.columns
    assert plata["autor_hash"].dropna().str.fullmatch(r"[0-9a-f]{64}").all()


def test_conservacion_total():
    """Bronce integrado = Plata + cuarentena (nada se borra en silencio)."""
    ruta_q = C.CUARENTENA / "cuarentena_ultima.csv"
    ruta_p = C.PLATA / "posts_clima_plata.parquet"
    if not (ruta_q.exists() and ruta_p.exists()):
        pytest.skip("Ejecute primero: python -m src.pipeline")
    posts, _ = I.integrar(I.leer_api(), I.leer_legacy())
    assert len(posts) == len(pd.read_parquet(ruta_p)) + len(pd.read_csv(ruta_q))
