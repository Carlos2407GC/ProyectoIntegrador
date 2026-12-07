"""
Registro de ingesta de la capa Bronce (manifiesto).

Cada archivo que entra a Bronce queda registrado con su procedencia, licencia, huella SHA-256,
tamaño y fecha de ingesta. Los archivos de Bronce son inmutables: si la huella cambia, el
pipeline se detiene (alguien modificó el dato crudo) en lugar de reprocesar en silencio.
"""
import hashlib
import json
from datetime import datetime

from src import config as C


_MEMO = {}


def sha256(ruta, bloque=1 << 20):
    """E3: memo por (ruta, tamaño, mtime) dentro del proceso; registrar y verificar ya no hashean dos veces."""
    st = ruta.stat() if hasattr(ruta, "stat") else __import__("os").stat(ruta)
    clave = (str(ruta), st.st_size, st.st_mtime_ns)
    if clave in _MEMO:
        return _MEMO[clave]
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(bloque), b""):
            h.update(b)
    _MEMO[clave] = h.hexdigest()
    return _MEMO[clave]


def cargar_manifiesto():
    if C.MANIFIESTO.exists():
        return json.loads(C.MANIFIESTO.read_text(encoding="utf-8"))
    return {"archivos": {}}


def registrar_bronce():
    """Registra los archivos nuevos y verifica la integridad de los ya registrados."""
    man = cargar_manifiesto()
    for rel, meta in C.FUENTES_BRONCE.items():
        ruta = C.RAIZ / rel
        if not ruta.exists():
            raise FileNotFoundError(f"Falta el archivo Bronce {rel}")
        huella = sha256(ruta)
        previo = man["archivos"].get(rel)
        if previo and previo["sha256"] != huella:
            raise RuntimeError(f"Integridad violada: {rel} cambió desde su ingesta ({previo['fecha_ingesta']}). "
                               "Bronce es inmutable: ingrese el dato como un archivo nuevo.")
        if not previo:
            n_lineas = sum(1 for _ in open(ruta, "rb")) if rel.endswith((".jsonl", ".csv")) else None
            man["archivos"][rel] = {**meta, "sha256": huella, "bytes": ruta.stat().st_size, "lineas": n_lineas,
                                    "registrado_en": datetime.now().astimezone().isoformat(timespec="seconds")}
    C.MANIFIESTO.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    return man


def fecha_ingesta(rel):
    return cargar_manifiesto()["archivos"][rel]["fecha_ingesta"]
