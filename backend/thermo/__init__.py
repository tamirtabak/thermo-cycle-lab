"""Thermodynamic cycle solvers.

solve(cycle, inputs) -> dict ready for JSON.
"""
from __future__ import annotations

from .core import InputError
from .cycles import gas, rankine, refrigeration

SOLVERS = {
    "rankine": rankine.solve,
    "brayton": gas.solve_brayton,
    "otto": gas.solve_otto,
    "diesel": gas.solve_diesel,
    "refrigeration": refrigeration.solve,
}


def solve(cycle: str, inputs: dict) -> dict:
    try:
        fn = SOLVERS[cycle.lower()]
    except KeyError:
        raise InputError(f"Unknown cycle '{cycle}'. Options: {', '.join(SOLVERS)}")
    clean = {k: (None if v == "" else v) for k, v in (inputs or {}).items()}
    return fn(clean).to_dict()


__all__ = ["solve", "SOLVERS", "InputError"]
