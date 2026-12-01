"""Thermodynamic cycle solvers.

solve(cycle, inputs) -> dict ready for JSON.
"""
from __future__ import annotations

from .core import InputError
from .limits import check as check_limits
from .cycles import gas, rankine, refrigeration
from .report import apply_fuel, enrich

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
    clean = apply_fuel(clean)
    field_warn = check_limits(cycle.lower(), clean)
    result = fn(clean).to_dict()
    result["field_warnings"] = field_warn
    result["warnings"] = list(field_warn.values()) + result["warnings"]
    # efficiencies the solver used (defaults included) for the plant panel
    used = {k: clean.get(k) for k in ("eta_boiler", "eta_comb", "LHV", "m_fuel")}
    return enrich(cycle.lower(), result, {**_DEFAULT_ETA.get(cycle.lower(), {}), **{k: v for k, v in used.items() if v is not None}})


_DEFAULT_ETA = {
    "rankine": {"eta_boiler": rankine.DEFAULTS["eta_boiler"], "LHV": rankine.DEFAULTS["LHV"]},
    "brayton": {"eta_comb": gas.BRAYTON_DEFAULTS["eta_comb"], "LHV": gas.BRAYTON_DEFAULTS["LHV"]},
    "otto": {"eta_comb": 1.0, "LHV": gas.GAS_DEFAULTS["LHV"]},
    "diesel": {"eta_comb": 1.0, "LHV": gas.GAS_DEFAULTS["LHV"]},
}


__all__ = ["solve", "SOLVERS", "InputError"]
