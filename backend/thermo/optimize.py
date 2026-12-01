"""'Optimize cycle': which inputs raise efficiency, and the best settings
inside practical limits for the same plant layout.

optimize(cycle, inputs) -> {
  objective: {key, label, value},
  levers:    one row per input: realistic step in the better direction and
             the efficiency gain it gives (sorted, biggest first),
  best:      all levers pushed together by coordinate search within limits,
  notes:     what does NOT change efficiency (flow rates, plant size, ...)
}
Every evaluation solves the real cycle with the same equations the app
shows, so the numbers match what the user sees after applying them.
"""
from __future__ import annotations

from .core import InputError
from .cycles import gas, rankine, refrigeration
from .fluids import R134A, WATER
from .report import apply_fuel

# key, label, unit, lo, hi, step, note
LEVERS = {
    "rankine": [
        ("T_high", "Turbine inlet T", "°C", 300.0, 620.0, 20.0, "Limited by boiler and turbine steel (creep) at about 600–620 °C."),
        ("P_high", "Boiler pressure (pump outlet)", "kPa", 1000.0, 25000.0, 1000.0, "Higher P raises the mean heat-addition temperature but makes the turbine exhaust wetter."),
        ("P_low", "Condenser pressure (pump inlet)", "kPa", 5.0, 100.0, 1.0, "Limited by cooling-water temperature: about 5 kPa (33 °C) is a practical floor."),
        ("eta_turbine", "η turbine", "", 0.5, 0.92, 0.02, "Better blading and sealing; about 0.92 is state of the art."),
        ("eta_pump", "η pump", "", 0.5, 0.90, 0.02, "Pump work is small, so this lever is weak."),
        ("eta_boiler", "η boiler", "", 0.5, 0.95, 0.02, "Less stack loss: economiser, air preheater, lower excess air."),
    ],
    "brayton": [
        ("T3", "Turbine inlet T", "K", 900.0, 1700.0, 50.0, "Limited by blade material and cooling, about 1700 K for industrial turbines."),
        ("rp", "Pressure ratio", "", 2.0, 40.0, 1.0, "With real η there is an optimum rp; past it, compressor work grows faster than turbine work."),
        ("eta_c", "η compressor", "", 0.5, 0.90, 0.02, "Best compressors reach about 0.90."),
        ("eta_t", "η turbine", "", 0.5, 0.92, 0.02, "Best turbines reach about 0.92."),
        ("eta_comb", "η combustor", "", 0.8, 0.99, 0.01, "Combustion is already near complete."),
    ],
    "otto": [
        ("r", "Compression ratio", "", 4.0, 12.0, 0.5, "Knock limits petrol engines to about r = 10–12."),
        ("eta_c", "η compression", "", 0.5, 1.0, 0.02, "Less friction and heat loss in compression."),
        ("eta_e", "η expansion", "", 0.5, 1.0, 0.02, "Less friction and heat loss in the power stroke."),
        ("eta_comb", "η combustion", "", 0.5, 1.0, 0.02, "More complete burning."),
    ],
    "diesel": [
        ("r", "Compression ratio", "", 12.0, 22.0, 1.0, "Higher r raises efficiency; peak cylinder pressure limits it to about 22."),
        ("rc", "Cut-off ratio φ", "", 1.2, 4.0, 0.1, "Shorter injection (smaller φ) is more efficient but gives less work per stroke."),
        ("eta_c", "η compression", "", 0.5, 1.0, 0.02, "Less friction and heat loss in compression."),
        ("eta_e", "η expansion", "", 0.5, 1.0, 0.02, "Less friction and heat loss in the power stroke."),
        ("eta_comb", "η combustion", "", 0.5, 1.0, 0.02, "More complete burning."),
    ],
    "refrigeration": [
        ("P_evap", "Evaporator pressure", "kPa", 50.0, 600.0, 10.0, "Higher evaporator T helps, but only as far as the cold space allows."),
        ("P_cond", "Condenser pressure", "kPa", 665.0, 2000.0, 20.0, "Lower condenser T helps, down to ambient + about 10 K (≈ 665 kPa for 25 °C)."),
        ("subcool", "Subcooling", "K", 0.0, 10.0, 1.0, "Subcooling adds cooling per kg at no compressor cost."),
        ("eta_c", "η compressor", "", 0.5, 0.90, 0.02, "Better compressors reach about 0.90."),
        ("superheat", "Superheat", "K", 0.0, 10.0, 1.0, "A few kelvin protect the compressor from liquid; more costs work."),
    ],
}

NOTES = {
    "rankine": "Steam flow, fuel flow and net power only set the plant size. They scale every kW figure but leave η unchanged.",
    "brayton": "Air flow, fuel flow and net power only set the plant size. They leave η unchanged. Inlet air temperature (ambient) also matters: cooler air means less compressor work.",
    "otto": "Engine size (air or fuel flow, power) leaves η unchanged. With constant cp, the ideal Otto η depends only on r and k.",
    "diesel": "Engine size (air or fuel flow, power) leaves η unchanged.",
    "refrigeration": "Cooling load and refrigerant flow only set the size. COP depends on the two pressures, sub/superheat and η compressor.",
}

# set by what the plant serves, not by the designer: shown as a lever, but the
# best-settings search leaves them alone
FIXED_IN_SEARCH = {"refrigeration": ("P_evap",)}

OBJ = {
    "rankine": ("eta_overall", "η overall (fuel → work)"),
    "brayton": ("eta_overall", "η overall (fuel → work)"),
    "otto": ("eta_overall", "η overall (fuel → work)"),
    "diesel": ("eta_overall", "η overall (fuel → work)"),
    "refrigeration": ("cop", "COP"),
}


def _metric(case, key):
    return next((m.value for m in case.metrics if m.key == key), None)


def _evaluate(cycle: str, p: dict):
    """Objective for one set of inputs, or None if infeasible.

    Returns (value, constraint_message_or_None)."""
    try:
        if cycle == "rankine":
            q = {**rankine.DEFAULTS, **p}
            if not q["P_low"] < q["P_high"]:
                return None, "P"
            Tsat = WATER.Tsat(q["P_high"]) if q["P_high"] < WATER.Pcrit else None
            if q.get("T_high") not in (None, "") and Tsat is not None and q["T_high"] < Tsat:
                return None, "T"
            c = rankine._case(q, float(q["eta_pump"]), float(q["eta_turbine"]), True, light=True)
            x4 = c.states[-1].x
            if x4 is not None and x4 < 0.88:
                return None, f"turbine exit quality {x4:.3f} < 0.88"
            return _metric(c, "eta_th") * float(q["eta_boiler"]), None
        if cycle == "brayton":
            q = {**gas.BRAYTON_DEFAULTS, **p}
            q["P2"] = None
            c = gas._brayton_case(q, gas._gas(q), float(q["eta_c"]), float(q["eta_t"]), True)
            w = _metric(c, "w_net")
            if w is None or w <= 0:
                return None, "no net work"
            return _metric(c, "eta_th") * float(q["eta_comb"]), None
        if cycle in ("otto", "diesel"):
            q = {**gas.PISTON_DEFAULTS, **p}
            c = gas._piston_case(cycle, q, gas._gas(q), float(q["eta_c"]), float(q["eta_e"]), True)
            w = _metric(c, "w_net")
            if w is None or w <= 0:
                return None, "no net work"
            return _metric(c, "eta_th") * float(q["eta_comb"]), None
        if cycle == "refrigeration":
            q = {**refrigeration.DEFAULTS, **p}
            if not q["P_evap"] < q["P_cond"] < R134A.Pcrit:
                return None, "P"
            c = refrigeration._case(q, float(q["eta_c"]), True, light=True)
            return _metric(c, "cop"), None
    except (InputError, ValueError, ZeroDivisionError):
        return None, "invalid"
    return None, "unknown cycle"


def _prepare(cycle: str, inputs: dict) -> dict:
    p = {k: v for k, v in (inputs or {}).items() if v not in (None, "")}
    p = apply_fuel(p)
    for k, v in list(p.items()):
        try:
            p[k] = float(v)
        except (TypeError, ValueError):
            pass
    if cycle == "refrigeration":
        if p.get("T_evap") is not None:
            p["P_evap"] = R134A.Psat(p.pop("T_evap"))
        if p.get("T_cond") is not None:
            p["P_cond"] = R134A.Psat(p.pop("T_cond"))
        p.setdefault("P_evap", refrigeration.DEFAULTS["P_evap"])
        p.setdefault("P_cond", refrigeration.DEFAULTS["P_cond"])
    if cycle == "rankine" and p.get("T_high") is None:
        P = p.get("P_high", rankine.DEFAULTS["P_high"])
        p["T_high"] = WATER.Tsat(P) if P < WATER.Pcrit else rankine.DEFAULTS["T_high"]
    defaults = {"rankine": rankine.DEFAULTS, "brayton": gas.BRAYTON_DEFAULTS,
                "otto": gas.PISTON_DEFAULTS, "diesel": {**gas.PISTON_DEFAULTS, "r": 18.0},
                "refrigeration": refrigeration.DEFAULTS}[cycle]
    for key, *_ in LEVERS[cycle]:
        if p.get(key) is None and defaults.get(key) is not None:
            p[key] = float(defaults[key])
    return p


def _levers(cycle: str, p: dict) -> list[tuple]:
    out = []
    for key, label, unit, lo, hi, step, note in LEVERS[cycle]:
        if p.get(key) is None:
            continue
        if cycle in ("otto", "diesel") and key == "rc" and p.get("T3"):
            continue
        cur = float(p[key])
        out.append((key, label, unit, min(lo, cur), max(hi, cur), step, note))
    if cycle == "diesel" and p.get("T3"):
        cur = float(p["T3"])
        out.insert(1, ("T3", "Peak temperature", "K", min(1200.0, cur), cur, 50.0,
                       "With r fixed, less fuel per stroke (lower T max) shortens injection and raises η, at the cost of power."))
    return out


def optimize(cycle: str, inputs: dict) -> dict:
    cycle = cycle.lower()
    if cycle not in LEVERS:
        raise InputError(f"No optimizer for '{cycle}'.")
    p = _prepare(cycle, inputs)
    base, why = _evaluate(cycle, p)
    if base is None:
        raise InputError(f"The current cycle can't be evaluated ({why}). Fix the inputs first.")
    okey, olabel = OBJ[cycle]
    levers = _levers(cycle, p)

    rows = []
    for key, label, unit, lo, hi, step, note in levers:
        cur = float(p[key])
        best_v, best_x, blocked = base, cur, None
        for d in (step, -step):
            x = min(hi, max(lo, cur + d))
            if x == cur:
                continue
            v, w = _evaluate(cycle, {**p, key: x})
            if v is None:
                blocked = blocked or w
                continue
            if v > best_v + 1e-12:
                best_v, best_x = v, x
        at_limit = best_x == cur
        rows.append({
            "key": key, "label": label, "unit": unit, "from": cur, "to": _round(key, best_x),
            "gain": best_v - base, "limit": [lo, hi], "note": note,
            "status": "ok" if not at_limit else ("blocked: " + blocked if blocked else "at practical limit"),
        })
    rows.sort(key=lambda r: -r["gain"])

    # coordinate search: push each lever while it helps, halve steps when stuck
    q = dict(p)
    cur_v = base
    steps = {l[0]: l[5] for l in levers if l[0] not in FIXED_IN_SEARCH.get(cycle, ())}
    bounds = {l[0]: (l[3], l[4]) for l in levers if l[0] in steps}
    for _ in range(60):
        improved = False
        for key in steps:
            for d in (steps[key], -steps[key]):
                lo, hi = bounds[key]
                x = min(hi, max(lo, q[key] + d))
                if x == q[key]:
                    continue
                v, _w = _evaluate(cycle, {**q, key: x})
                if v is not None and v > cur_v + 1e-9:
                    q[key], cur_v, improved = x, v, True
                    break
        if not improved:
            small = True
            for key, (key_lo, key_hi) in bounds.items():
                steps[key] /= 2
                if steps[key] > (key_hi - key_lo) / 400:
                    small = False
            if small:
                break

    changes = []
    for key, label, unit, *_ in levers:
        if key not in steps:
            continue
        if abs(q[key] - p[key]) > 1e-9:
            changes.append({"key": key, "label": label, "unit": unit, "from": p[key], "to": _round(key, q[key])})
    apply = {c["key"]: c["to"] for c in changes}
    final, _w = _evaluate(cycle, {**q, **apply})
    if final is None:
        final = cur_v
        apply = {c["key"]: q[c["key"]] for c in changes}

    return {
        "objective": {"key": okey, "label": olabel, "value": base},
        "levers": rows,
        "best": {"value": final, "gain": final - base, "changes": changes, "apply": apply},
        "notes": [NOTES[cycle]]
        + (["Best settings keep turbine exit quality ≥ 0.88 (blade erosion limit)."] if cycle == "rankine" else [])
        + (["Best settings keep the evaporator pressure: it is set by how cold the space must be."] if cycle == "refrigeration" else []),
    }


def _round(key: str, x: float) -> float:
    if key.startswith("eta"):
        return round(x, 3)
    if key in ("rp", "r", "rc"):
        return round(x, 2)
    if key in ("P_high",):
        return round(x / 10) * 10
    return round(x, 1)
