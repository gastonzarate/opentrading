"""Corre research/round4_hf/f1_shadow.py sin abrir nada en ~/Documents.

run_round8.py (congelado, no se toca) carga al importarse .../Documents/.../research/validation/dsr.py.
Bajo launchd, TCC bloquea ese open() y la sombra diaria se cuelga hasta el timeout. Este shim redirige
solo esa ruta a una copia verificada por sha256 y después corre f1_shadow.py igual que antes.
Uso: python shadow_shim.py <ruta f1_shadow.py> [args de f1_shadow]
"""
import hashlib
import importlib.util
import os
import runpy
import sys

DSR_DOCUMENTS = "/Users/gaston/Documents/Code/opentrading/research/validation/dsr.py"
DSR_SHA256 = "74bccf952d267c0a6e7bb4fce02b7689d48aa76b15702a71348caf8b4f5c1860"
DSR_COPY = os.environ.get("F1_DSR_PY", os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "dsr.py"))


def install(copy=DSR_COPY):
    if hashlib.sha256(open(copy, "rb").read()).hexdigest() != DSR_SHA256:
        raise SystemExit(f"{copy}: sha256 distinto de dsr.py verificado")
    orig = importlib.util.spec_from_file_location

    def spec_from_file_location(name, location=None, *a, **kw):
        return orig(name, copy if str(location) == DSR_DOCUMENTS else location, *a, **kw)

    importlib.util.spec_from_file_location = spec_from_file_location


if __name__ == "__main__":
    install()
    script = os.path.abspath(sys.argv[1])
    sys.argv = [script] + sys.argv[2:]
    sys.path.insert(0, os.path.dirname(script))
    runpy.run_path(script, run_name="__main__")
