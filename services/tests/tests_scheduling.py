"""
Tests for the dynamic-cadence parse/clamp logic (pure).
"""
from apps.genflows.trading_futures.scheduling import decide_next_run_minutes, parse_next_run_minutes
from dataclasses import replace

from apps.genflows.trading_futures.strategy_config import STRATEGY

# The live STRATEGY runs in LEARNING MODE (max_run_minutes=15, prod value 60; see
# strategy_config.py). The clamp logic is tested against the prod bounds so the
# tests don't break each time the learning-mode knobs move.
PROD = replace(STRATEGY, max_run_minutes=60)


def test_parse_extracts_minutes():
    assert parse_next_run_minutes("blah\nNEXT_RUN_MINUTES: 30\nmore") == 30
    assert parse_next_run_minutes("next_run_minutes:  5") == 5


def test_parse_returns_none_when_absent_or_bad():
    assert parse_next_run_minutes("no directive here") is None
    assert parse_next_run_minutes("") is None
    assert parse_next_run_minutes(None) is None


def test_decide_passes_through_within_bounds():
    assert decide_next_run_minutes(20, PROD) == 20


def test_decide_clamps_to_min_and_max():
    assert decide_next_run_minutes(0) == STRATEGY.min_run_minutes
    assert decide_next_run_minutes(9999) == STRATEGY.max_run_minutes
    assert decide_next_run_minutes(9999, PROD) == 60


def test_decide_respects_agent_value_regardless_of_positions():
    # The agent decides the cadence; an open position no longer tightens the
    # ceiling. Only the general [min, max] bounds apply.
    assert decide_next_run_minutes(45, PROD) == 45


def test_decide_uses_default_when_missing():
    assert decide_next_run_minutes(None) == STRATEGY.default_run_minutes
