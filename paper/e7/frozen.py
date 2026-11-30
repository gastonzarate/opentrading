"""Carga y verifica el congelado de la cartera 7E V1 (commit e430825).

El paper de 7E no define reglas propias: importa las funciones de investigación
congeladas. Antes de operar comprueba que cada archivo listado en `code_sha256`
coincide byte a byte con lo congelado; si no, no opera.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

FROZEN_COMMIT = "e430825"
RESEARCH_WT = Path(os.environ.get("E7_RESEARCH_WT", str(Path.home() / ".cache/opentrading_round4/wt")))
RESEARCH_DIR = RESEARCH_WT / "research/round4_hf"
FROZEN_REL = "research/round4_hf/FROZEN_7E_V1_forward.json"
# sha256 del blob FROZEN_7E_V1_forward.json en e430825. Permite operar desde una copia
# (E7_FROZEN_JSON) sin llamar a git: bajo launchd, git no puede leer ~/Documents (TCC).
FROZEN_JSON_SHA256 = "e352d796c1b07994b597f7084188b68f0f3b27974c994abc9901578e5fd458b1"
FROZEN_JSON = os.environ.get("E7_FROZEN_JSON")
MEMBERS = ("F1", "E2", "E3", "D2", "M7")


class FrozenMismatch(RuntimeError):
    pass


@dataclass(frozen=True)
class Frozen:
    spec: dict
    research_dir: Path

    @property
    def weights(self) -> dict:
        return self.spec["weights"]

    def params(self, member: str):
        return self.spec["members"][member]["params"]


def load_spec(commit: str = FROZEN_COMMIT, wt: Path = RESEARCH_WT) -> dict:
    """Lee el JSON tal como quedó en el commit congelado (no del working tree).

    Con E7_FROZEN_JSON lee esa copia, y solo la acepta si su sha256 es el del blob congelado.
    """
    if FROZEN_JSON and commit == FROZEN_COMMIT:
        raw = Path(FROZEN_JSON).read_bytes()
    else:
        raw = subprocess.check_output(["git", "-C", str(wt), "show", f"{commit}:{FROZEN_REL}"])
    if commit == FROZEN_COMMIT and hashlib.sha256(raw).hexdigest() != FROZEN_JSON_SHA256:
        raise FrozenMismatch(f"{FROZEN_REL}: sha256 distinto del congelado {FROZEN_COMMIT}")
    return json.loads(raw)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(spec: dict, research_dir: Path = RESEARCH_DIR) -> list[str]:
    """Devuelve la lista de discrepancias (vacía = todo coincide)."""
    problems = []
    for name, want in spec["code_sha256"].items():
        p = research_dir / name
        if not p.exists():
            problems.append(f"{name}: falta")
        elif sha256(p) != want:
            problems.append(f"{name}: sha256 distinto")
    if set(spec["weights"]) != set(MEMBERS):
        problems.append(f"miembros {sorted(spec['weights'])} != {sorted(MEMBERS)}")
    if abs(sum(spec["weights"].values()) - 1.0) > 1e-9:
        problems.append("los pesos no suman 1")
    return problems


def load(commit: str = FROZEN_COMMIT, wt: Path = RESEARCH_WT) -> Frozen:
    spec = load_spec(commit, wt)
    rd = wt / "research/round4_hf"
    problems = verify(spec, rd)
    if problems:
        raise FrozenMismatch("; ".join(problems))
    return Frozen(spec=spec, research_dir=rd)
