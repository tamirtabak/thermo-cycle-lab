"""Property sources.

RealFluid wraps CoolProp (IAPWS-95 for water, Tillner-Roth & Baehr for R134a)
and converts to course units: kPa, °C, kJ/kg, kJ/kg.K, m3/kg.

IdealGas implements the cold-air-standard model (constant cp, cv, k) used in
the Brayton / Otto / Diesel formula sheets.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import CoolProp.CoolProp as CP

from .core import State

K0 = 273.15


class RealFluid:
    def __init__(self, name: str, coolprop_name: str):
        self.name = name
        self.cp_name = coolprop_name
        self.Pcrit = CP.PropsSI("Pcrit", coolprop_name) / 1e3
        self.Tcrit = CP.PropsSI("Tcrit", coolprop_name) - K0
        self.Ptrip = CP.PropsSI("ptriple", coolprop_name) / 1e3

    # -- raw lookups -----------------------------------------------------
    def _props(self, k1: str, v1: float, k2: str, v2: float) -> dict:
        f = self.cp_name
        out = {}
        for key, ck, scale, off in (("T", "T", 1, -K0), ("P", "P", 1e-3, 0),
                                    ("h", "H", 1e-3, 0), ("s", "S", 1e-3, 0),
                                    ("u", "U", 1e-3, 0), ("d", "D", 1, 0),
                                    ("Q", "Q", 1, 0)):
            out[key] = CP.PropsSI(ck, k1, v1, k2, v2, f) * scale + off
        out["v"] = 1.0 / out["d"]
        return out

    @staticmethod
    def _si(key: str, val: float) -> tuple[str, float]:
        return {
            "P": ("P", val * 1e3), "T": ("T", val + K0), "h": ("H", val * 1e3),
            "s": ("S", val * 1e3), "x": ("Q", val),
        }[key]

    def state(self, sid: str, label: str = "", **two) -> State:
        """Build a State from exactly two of P, T, h, s, x."""
        (k1, v1), (k2, v2) = list(two.items())
        a = self._si(k1, v1)
        b = self._si(k2, v2)
        p = self._props(a[0], a[1], b[0], b[1])
        x = p["Q"] if 0.0 <= p["Q"] <= 1.0 else None
        st = State(sid, label, P=p["P"], T=p["T"], x=x, v=p["v"], h=p["h"],
                   s=p["s"], u=p["u"])
        st.phase = self.phase(p["P"], p["T"], x)
        return st

    def phase(self, P: float, T: float, x: float | None) -> str:
        if x is not None:
            return "sat. mixture" if 0 < x < 1 else ("sat. liquid" if x == 0 else "sat. vapour")
        if P >= self.Pcrit and T >= self.Tcrit:
            return "supercritical"
        Tsat = self.Tsat(P) if P < self.Pcrit else self.Tcrit
        return "compressed liquid" if T < Tsat else "superheated vapour"

    def sat(self, P: float) -> dict:
        """Saturation properties at P (kPa): f, g, fg values."""
        f = self._props("P", P * 1e3, "Q", 0)
        g = self._props("P", P * 1e3, "Q", 1)
        return {"T": f["T"], "vf": f["v"], "vg": g["v"], "hf": f["h"],
                "hg": g["h"], "hfg": g["h"] - f["h"], "sf": f["s"],
                "sg": g["s"], "sfg": g["s"] - f["s"]}

    def Tsat(self, P: float) -> float:
        return CP.PropsSI("T", "P", P * 1e3, "Q", 0, self.cp_name) - K0

    def Psat(self, T: float) -> float:
        return CP.PropsSI("P", "T", T + K0, "Q", 0, self.cp_name) / 1e3

    def dome(self, n: int = 60) -> dict[str, list[float]]:
        """Saturation dome for T-s and P-h plots."""
        Tlo = max(self.Tsat(self.Ptrip * 1.01), -60) if self.name == "R134a" else 0.01
        Thi = self.Tcrit - 0.05
        Ts = [Tlo + (Thi - Tlo) * (1 - (1 - i / (n - 1)) ** 1.6) for i in range(n)]
        liq, vap = [], []
        for T in Ts:
            liq.append(self._props("T", T + K0, "Q", 0))
            vap.append(self._props("T", T + K0, "Q", 1))
        pts = liq + vap[::-1]
        return {"T": [p["T"] for p in pts], "s": [p["s"] for p in pts],
                "P": [p["P"] for p in pts], "h": [p["h"] for p in pts]}

    def isobar(self, P: float, h_a: float, h_b: float, n: int = 40) -> dict:
        """Constant-pressure line sampled in h (crosses the dome correctly)."""
        out = {"T": [], "s": [], "P": [], "h": []}
        for i in range(n + 1):
            h = h_a + (h_b - h_a) * i / n
            p = self._props("P", P * 1e3, "H", h * 1e3)
            for k in out:
                out[k].append(p[k] if k != "P" else P)
        return out


# Course tables (Cengel) use the ASHRAE reference for R134a: h = s = 0 for
# saturated liquid at -40 °C. Water keeps the IAPWS reference (triple point).
CP.set_reference_state("R134a", "ASHRAE")

WATER = RealFluid("Water", "Water")
R134A = RealFluid("R134a", "R134a")


@dataclass
class IdealGas:
    name: str
    cp: float   # kJ/kg.K
    k: float

    @property
    def cv(self) -> float:
        return self.cp / self.k

    @property
    def R(self) -> float:
        return self.cp - self.cv

    # reference state for s: T0 = 298.15 K, P0 = 100 kPa (s0 = 0)
    T0 = 298.15
    P0 = 100.0

    def s(self, T: float, P: float) -> float:
        return self.cp * math.log(T / self.T0) - self.R * math.log(P / self.P0)

    def state(self, sid: str, label: str, T: float, P: float) -> State:
        v = self.R * T / P
        return State(sid, label, P=P, T=T, v=v, h=self.cp * T, u=self.cv * T,
                     s=self.s(T, P), phase="gas")

    def path(self, a: State, b: State, kind: str, n: int = 30) -> dict:
        """Process line between two states.

        kind: 'P' constant pressure, 'v' constant volume, 'line' straight in T-s
        (isentropic or irreversible compression/expansion drawn as a chord).
        """
        out = {"T": [], "s": [], "P": [], "h": []}
        for i in range(n + 1):
            f = i / n
            if kind == "P":
                T = a.T + (b.T - a.T) * f
                P = a.P
            elif kind == "v":
                T = a.T + (b.T - a.T) * f
                P = self.R * T / a.v
            else:
                T = a.T + (b.T - a.T) * f
                P = a.P * (b.P / a.P) ** f
                if kind == "line":
                    s = a.s + (b.s - a.s) * f
                    out["T"].append(T); out["s"].append(s)
                    out["P"].append(P); out["h"].append(self.cp * T)
                    continue
            out["T"].append(T); out["s"].append(self.s(T, P))
            out["P"].append(P); out["h"].append(self.cp * T)
        return out


GASES = {
    "air": IdealGas("Air", 1.005, 1.4),
    "helium": IdealGas("Helium", 5.1926, 1.667),
    "argon": IdealGas("Argon", 0.5203, 1.667),
}


def gas_from_inputs(name: str = "air", cp: float | None = None,
                    k: float | None = None) -> IdealGas:
    base = GASES.get(name.lower(), GASES["air"])
    if name.lower() == "custom" or cp or k:
        return IdealGas("Custom" if name.lower() == "custom" else base.name,
                        cp or base.cp, k or base.k)
    return base
