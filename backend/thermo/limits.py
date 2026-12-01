"""Range checks for user inputs.

Each rule: key, hard low, soft low, soft high, hard high, unit, typical range.
Outside the hard limits the solver refuses (the tables or the physics stop
there). Outside the soft limits it solves but warns, so a student sees that
the number is unusual for a real plant.
"""
from __future__ import annotations

from .core import InputError

INF = float("inf")

# (key, hard_lo, soft_lo, soft_hi, hard_hi, unit, label, typical)
RULES = {
    "rankine": [
        ("P_low", 0.6117, 2.0, 100.0, 22064.0, "kPa", "Pump inlet / condenser P",
         "5–15 kPa (cooling water at 15–35 °C)"),
        ("P_high", 0.6117, 1000.0, 30000.0, 100000.0, "kPa", "Pump outlet / boiler P",
         "1–25 MPa; up to ~30 MPa in supercritical plants"),
        ("T_high", -INF, -INF, 650.0, 1300.0, "°C", "Turbine inlet T",
         "450–620 °C (steel creep limit)"),
        ("eta_pump", 0.0, 0.5, 0.95, 1.0, "", "η pump", "0.7–0.9"),
        ("eta_turbine", 0.0, 0.5, 0.95, 1.0, "", "η turbine", "0.8–0.92"),
        ("eta_boiler", 0.0, 0.6, 0.98, 1.0, "", "η boiler", "0.85–0.95"),
    ],
    "brayton": [
        ("P1", 0.0, 50.0, 200.0, INF, "kPa", "Compressor inlet P", "about 100 kPa"),
        ("T1", 0.0, 220.0, 330.0, INF, "K", "Compressor inlet T", "260–320 K (ambient air)"),
        ("rp", 1.0, 2.0, 40.0, 200.0, "", "Pressure ratio", "8–40"),
        ("T3", 0.0, 800.0, 1900.0, 3000.0, "K", "Turbine inlet T", "1200–1800 K"),
        ("eta_c", 0.0, 0.6, 0.95, 1.0, "", "η compressor", "0.8–0.9"),
        ("eta_t", 0.0, 0.6, 0.95, 1.0, "", "η turbine", "0.85–0.92"),
        ("eta_comb", 0.0, 0.8, 1.0, 1.0, "", "η combustor", "0.95–0.99"),
    ],
    "otto": [
        ("P1", 0.0, 50.0, 200.0, INF, "kPa", "P1", "about 100 kPa"),
        ("T1", 0.0, 220.0, 400.0, INF, "K", "T1", "290–350 K"),
        ("r", 1.0, 4.0, 13.0, 50.0, "", "Compression ratio", "8–12 (knock limits it)"),
        ("q_in", 0.0, 200.0, 3000.0, INF, "kJ/kg", "q in", "1500–2500 kJ/kg"),
        ("T3", 0.0, -INF, 3000.0, 5000.0, "K", "T max", "2000–2800 K"),
        ("eta_c", 0.0, 0.6, 1.0, 1.0, "", "η compression", "0.85–1"),
        ("eta_e", 0.0, 0.6, 1.0, 1.0, "", "η expansion", "0.85–1"),
    ],
    "diesel": [
        ("P1", 0.0, 50.0, 200.0, INF, "kPa", "P1", "about 100 kPa"),
        ("T1", 0.0, 220.0, 400.0, INF, "K", "T1", "290–350 K"),
        ("r", 1.0, 12.0, 25.0, 50.0, "", "Compression ratio", "14–22"),
        ("rc", 1.0, 1.1, 4.0, INF, "", "Cut-off ratio φ", "1.5–3"),
        ("T3", 0.0, -INF, 3000.0, 5000.0, "K", "T max", "1800–2600 K"),
        ("eta_c", 0.0, 0.6, 1.0, 1.0, "", "η compression", "0.85–1"),
        ("eta_e", 0.0, 0.6, 1.0, 1.0, "", "η expansion", "0.85–1"),
    ],
    "refrigeration": [
        ("P_evap", 10.0, 50.0, 600.0, 4059.0, "kPa", "Evaporator P", "60–400 kPa (−37 to 9 °C)"),
        ("P_cond", 10.0, 500.0, 2000.0, 4059.0, "kPa", "Condenser P", "600–1600 kPa (22 to 58 °C)"),
        ("eta_c", 0.0, 0.5, 0.95, 1.0, "", "η compressor", "0.7–0.9"),
        ("superheat", 0.0, -INF, 30.0, 100.0, "K", "Superheat", "0–10 K"),
        ("subcool", 0.0, -INF, 20.0, 60.0, "K", "Subcool", "0–10 K"),
    ],
}


def _fmt(x: float, unit: str) -> str:
    if unit == "kPa" and abs(x) >= 1000:
        return f"{x / 1000:g} MPa"
    return f"{x:g} {unit}".strip()


def check(cycle: str, inputs: dict) -> dict[str, str]:
    """Raise InputError outside hard limits; return {key: warning} for soft ones."""
    warns: dict[str, str] = {}
    for key, hlo, slo, shi, hhi, unit, label, typical in RULES.get(cycle, []):
        raw = inputs.get(key)
        if raw is None or raw == "":
            continue
        try:
            x = float(raw)
        except (TypeError, ValueError):
            raise InputError(f"{label}: '{raw}' is not a number.")
        strict_lo = key.startswith("eta") or key in ("P1", "T1", "P_low", "P_high", "rp", "r", "rc", "T3", "q_in")
        if (x <= hlo if strict_lo else x < hlo) or x > hhi:
            raise InputError(f"{label} = {_fmt(x, unit)} is out of range. Typical: {typical}.")
        if x < slo:
            warns[key] = f"{label} = {_fmt(x, unit)} is unusually low. Typical: {typical}."
        elif x > shi:
            warns[key] = f"{label} = {_fmt(x, unit)} is unusually high. Typical: {typical}."
    if cycle == "rankine":
        P = inputs.get("P_high")
        if P not in (None, "") and 22064 <= float(P) <= 30000 and "P_high" not in warns:
            warns["P_high"] = "Boiler pressure is supercritical (above 22.06 MPa): water heats up without boiling, so there is no flat phase-change line."
    return warns
