"""Pruebas de la E3 (errores corregidos y dataset publicado):  python -m pytest -q"""
import hashlib
import json

import pandas as pd
import pytest

from src import config as C, integracion as I

PUB = C.RAIZ / "publicacion" / "observatorio-clima-urbano-mx"


def test_salt_ausente_o_debil_falla_cerrado(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "RAIZ", tmp_path)                  # sin .env
    for valor in ["", "corto"]:
        monkeypatch.setenv(C.SALT_ENV, valor)
        with pytest.raises(RuntimeError, match="PII_SALT"):
            I.seudonimizar("user_1")


def test_respaldo_por_campo_recupera_valor_valido_de_la_otra_fuente():
    comunes = dict(subreddit="colima", ciudad="Colima", autor="u", creado_local=pd.Timestamp("2026-10-15 12:00"),
                   titulo="Hace calor", texto=None, score=10.0, num_comentarios=3.0, flair=None)
    api = pd.DataFrame([dict(bronce_archivo="data/bronze/a.jsonl", bronce_linea=1, post_id="1q0aaaa", fuente="api",
                             capturado_en=pd.Timestamp("2026-10-20"), upvote_ratio=1.7, **comunes)])
    leg = pd.DataFrame([dict(bronce_archivo="data/bronze/b.csv", bronce_linea=2, post_id="1q0aaaa", fuente="legacy_csv",
                             capturado_en=pd.Timestamp("2026-10-18"), upvote_ratio=0.91, fecha_texto_original="",
                             votos_texto_original="10", conflicto_ciudad=False, **comunes)])
    for d in (api, leg):
        d["fecha_texto_original"] = d.get("fecha_texto_original", "")
        d["votos_texto_original"] = d.get("votos_texto_original", "")
        d["conflicto_ciudad"] = False
    posts, _ = I.integrar(api, leg)
    fila = posts.iloc[0]
    assert fila["upvote_ratio"] == pytest.approx(0.91)
    assert "upvote_ratio" in fila["respaldo_campo"]
    assert fila["fuente"] == "api"                            # la prioridad de fuente se mantiene


def test_linea_bronce_corrupta_no_detiene_la_lectura(tmp_path):
    f = tmp_path / "data" / "bronze" / "x.jsonl"
    f.parent.mkdir(parents=True)
    buena = {"kind": "t3", "data": {"id": "1q0bbbb", "subreddit": "Colima", "author": "u", "created_utc": 1792000000.0,
                                     "title": "x", "selftext": "", "score": 1, "upvote_ratio": 0.9, "num_comments": 0},
             "_capturado_en": "2026-10-20T00:00:00+00:00"}
    f.write_text(json.dumps(buena) + "\n" + '{"kind": "t3", "data": {"id": "1q0cc' + "\n", encoding="utf-8")
    orig = C.RAIZ
    try:
        C.RAIZ = tmp_path
        I.LINEAS_INVALIDAS.clear()
        df = I.leer_api(f)
    finally:
        C.RAIZ = orig
    assert len(df) == 1 and len(I.LINEAS_INVALIDAS) == 1
    assert I.LINEAS_INVALIDAS[0]["bronce_linea"] == 2


@pytest.mark.skipif(not PUB.exists(), reason="Ejecute primero: python -m src.publicar")
def test_dataset_publicado_integro_y_documentado():
    for linea in (PUB / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, ruta = linea.split("  ", 1)
        assert hashlib.sha256((PUB / ruta).read_bytes()).hexdigest() == h, ruta
    dicc = pd.read_csv(PUB / "diccionario_datos.csv")
    assert dicc["descripcion"].fillna("").str.len().gt(0).all()
    assert "CC BY 4.0" in (PUB / "LICENSE.txt").read_text(encoding="utf-8")
    assert set(dicc.loc[dicc.archivo.str.startswith("sintetico"), "componente"]) == {"SINTÉTICO"}


@pytest.mark.skipif(not PUB.exists(), reason="Ejecute primero: python -m src.publicar")
def test_dataset_publicado_sin_datos_personales():
    prohibidas = {"autor", "autor_hash", "titulo", "texto", "post_id", "usuario"}
    for f in PUB.rglob("*.csv"):
        assert not prohibidas & set(pd.read_csv(f, nrows=1).columns), f.name
