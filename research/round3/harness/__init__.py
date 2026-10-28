"""Harness de backtest de la ronda 3 (ver README.md en esta carpeta).

Uso típico desde research/round3/tests/<ID>.py:

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
    from harness import battery, data, verdict, align
"""
from . import align, battery, cache, data, events, pnl, stats, verdict  # noqa: F401
from .align import cut_to_data_end, data_end  # noqa: F401
from .verdict import EDGE, GATED, REFUTED, RONLY, WEAK  # noqa: F401

__version__ = verdict.HARNESS_VERSION
