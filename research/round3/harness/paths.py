"""Rutas compartidas. Los datos viven fuera del repo; los resultados, dentro."""
from __future__ import annotations

import os
from pathlib import Path

# Raíz de caché compartida entre worktrees. Se puede redirigir (p. ej. en tests).
CACHE_ROOT = Path(os.environ.get("OT_RESEARCH_CACHE", Path.home() / ".cache" / "opentrading-research"))
DATA_DIR = CACHE_ROOT / "data"
VENV_DIR = CACHE_ROOT / "venv"

ROUND3_DIR = Path(__file__).resolve().parents[1]  # research/round3
RESULTS_DIR = Path(os.environ.get("OT_RESULTS_DIR", ROUND3_DIR / "results"))
TESTS_DIR = ROUND3_DIR / "tests"


def data_dir() -> Path:
    """Directorio de datos (se reevalúa por si OT_RESEARCH_CACHE cambia en runtime)."""
    root = Path(os.environ.get("OT_RESEARCH_CACHE", CACHE_ROOT))
    return root / "data"


def results_dir() -> Path:
    return Path(os.environ.get("OT_RESULTS_DIR", RESULTS_DIR))
