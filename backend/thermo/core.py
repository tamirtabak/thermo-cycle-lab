"""Shared building blocks: state points, step recorder, result container.

Every number the UI shows carries a LaTeX string that explains where it came
from. Solvers fill these in while they compute, so the explanation can never
drift from the value.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def fmt(x: float | None, nd: int = 4) -> str:
    """Format a number for LaTeX: trims trailing zeros, keeps sign."""
    if x is None:
        return r"\text{--}"
    if x == 0:
        return "0"
    ax = abs(x)
    if ax >= 1e5 or ax < 1e-3:
        m, e = f"{x:.{nd}e}".split("e")
        return rf"{m}\times10^{{{int(e)}}}"
    s = f"{x:.{nd}f}".rstrip("0").rstrip(".")
    return s


@dataclass
class State:
    """One numbered point on the cycle."""

    id: str                      # "1", "2s", "2", ...
    label: str = ""              # e.g. "Pump inlet, sat. liquid"
    P: float | None = None       # kPa
    T: float | None = None       # °C for vapour cycles, K for gas cycles
    x: float | None = None       # quality, None if not two-phase
    v: float | None = None       # m3/kg
    h: float | None = None       # kJ/kg
    s: float | None = None       # kJ/kg.K
    u: float | None = None       # kJ/kg
    phase: str = ""
    steps: dict[str, str] = field(default_factory=dict)

    def step(self, prop: str, latex: str) -> None:
        self.steps[prop] = latex

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "label": self.label, "P": self.P, "T": self.T,
            "x": self.x, "v": self.v, "h": self.h, "s": self.s, "u": self.u,
            "phase": self.phase, "steps": self.steps,
        }


@dataclass
class Metric:
    key: str
    label: str
    value: float | None
    unit: str = ""
    latex: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"key": self.key, "label": self.label, "value": self.value,
                "unit": self.unit, "latex": self.latex}


@dataclass
class CaseResult:
    """Result for one case (ideal or real)."""

    states: list[State]
    metrics: list[Metric]
    paths: list[dict[str, Any]]   # process lines for T-s and P-h plots

    def to_dict(self) -> dict[str, Any]:
        return {
            "states": [s.to_dict() for s in self.states],
            "metrics": [m.to_dict() for m in self.metrics],
            "paths": self.paths,
        }


@dataclass
class CycleResult:
    cycle: str
    units: dict[str, str]
    ideal: CaseResult
    real: CaseResult
    dome: dict[str, list[float]] | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "cycle": self.cycle, "units": self.units,
            "ideal": self.ideal.to_dict(), "real": self.real.to_dict(),
            "dome": self.dome, "warnings": self.warnings,
        }


class InputError(ValueError):
    """Raised for inputs that cannot produce a physical cycle."""


def flow_metrics(w_net: float, q_in: float, *, W_dot: float | None,
                 m_dot: float | None, eta_heat: float, LHV: float | None,
                 m_fuel: float | None, fluid_word: str,
                 heat_word: str = "boiler") -> list[Metric]:
    """Mass flow, power and fuel consumption from per-kg results.

    Exactly one of W_dot (kW net power), m_dot (kg/s working fluid) or
    m_fuel (kg/s fuel) sets the scale. Fuel needs the heating value.
    """
    out: list[Metric] = []
    if w_net <= 0:
        return out
    eh = eta_heat
    if W_dot:
        m = W_dot / w_net
        out.append(Metric("m_dot", f"ṁ {fluid_word}", m, "kg/s",
                          rf"\dot m=\frac{{\dot W_{{net}}}}{{w_{{net}}}}=\frac{{{fmt(W_dot)}}}{{{fmt(w_net)}}}={fmt(m)}\ \tfrac{{kg}}{{s}}"))
    elif m_dot:
        m = float(m_dot)
        out.append(Metric("m_dot", f"ṁ {fluid_word}", m, "kg/s",
                          rf"\dot m={fmt(m)}\ \tfrac{{kg}}{{s}}\ \text{{(given)}}"))
    elif m_fuel and LHV:
        Q = m_fuel * LHV * eh
        m = Q / q_in
        out.append(Metric("m_dot", f"ṁ {fluid_word}", m, "kg/s",
                          rf"\dot m=\frac{{\dot m_f\,LHV\,\eta_{{{heat_word}}}}}{{q_{{in}}}}=\frac{{{fmt(m_fuel)}\cdot{fmt(LHV)}\cdot{fmt(eh)}}}{{{fmt(q_in)}}}={fmt(m)}\ \tfrac{{kg}}{{s}}"))
    else:
        return out
    W = m * w_net
    Q = m * q_in
    if not W_dot:
        out.append(Metric("W_dot", "Net power", W, "kW",
                          rf"\dot W_{{net}}=\dot m\,w_{{net}}={fmt(m)}\cdot{fmt(w_net)}={fmt(W)}\ kW"))
    out.append(Metric("Q_dot_in", "Heat input", Q, "kW",
                      rf"\dot Q_{{in}}=\dot m\,q_{{in}}={fmt(m)}\cdot{fmt(q_in)}={fmt(Q)}\ kW"))
    if LHV and not m_fuel:
        mf = Q / (eh * LHV)
        out.append(Metric("m_fuel", "Fuel use", mf, "kg/s",
                          rf"\dot m_f=\frac{{\dot Q_{{in}}}}{{\eta_{{{heat_word}}}\,LHV}}=\frac{{{fmt(Q)}}}{{{fmt(eh)}\cdot{fmt(LHV)}}}={fmt(mf)}\ \tfrac{{kg}}{{s}}"))
        out.append(Metric("fuel_h", "Fuel use", mf * 3.6, "t/h",
                          rf"{fmt(mf)}\ \tfrac{{kg}}{{s}}\times3.6={fmt(mf*3.6)}\ \tfrac{{t}}{{h}}"))
    if LHV:
        eo = W / (Q / eh)
        out.append(Metric("eta_overall", "η overall", eo, "",
                          rf"\eta_{{overall}}=\eta_{{th}}\,\eta_{{{heat_word}}}=\frac{{\dot W_{{net}}}}{{\dot m_f\,LHV}}={fmt(eo)}"))
    return out
