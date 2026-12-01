"""Post-processing shared by all cycles.

Adds to each solved case:
  stages  - the cycle split process by process (pump, boiler, ...), each with
            its energy term and the equations of the states it produces
  plant   - mass flows, powers, fuel use, cycle / overall / Carnot efficiency,
            each with a full derivation chain
and to the result:
  fuels   - the same plant run on each fuel, for comparison
"""
from __future__ import annotations

from .core import fmt

K0 = 273.15

# Lower heating values (kJ/kg) and CO2 per kg of fuel burned (kg/kg).
# Typical published values (about; real fuels vary by grade).
FUELS = {
    "lng":      {"name": "Natural gas / LNG", "LHV": 50000.0, "CO2": 2.75},
    "diesel":   {"name": "Diesel",            "LHV": 42800.0, "CO2": 3.16},
    "gasoline": {"name": "Gasoline",          "LHV": 44000.0, "CO2": 3.09},
    "fueloil":  {"name": "Heavy fuel oil",    "LHV": 40500.0, "CO2": 3.11},
    "coal":     {"name": "Coal (bituminous)", "LHV": 27000.0, "CO2": 2.50},
    "hydrogen": {"name": "Hydrogen",          "LHV": 120000.0, "CO2": 0.0},
    "biomass":  {"name": "Wood pellets",      "LHV": 17000.0, "CO2": 1.70},
}

# (from, to, name, canvas role, kind, energy metric key, symbol, states shown, process)
STAGES = {
    "rankine": [
        ("1", "2", "Pump", "pump", "work_in", "w_p", "w_p", ["2s", "2"], r"s=\text{const (ideal)}"),
        ("2", "3", "Boiler", "boiler", "heat_in", "q_in", "q_{in}", ["3"], r"P=\text{const}"),
        ("3", "4", "Turbine", "turbine", "work_out", "w_t", "w_t", ["4s", "4"], r"s=\text{const (ideal)}"),
        ("4", "1", "Condenser", "condenser", "heat_out", "q_out", "q_{out}", ["1"], r"P=\text{const}"),
    ],
    "brayton": [
        ("1", "2", "Compressor", "compressor", "work_in", "w_c", "w_c", ["2s", "2"], r"s=\text{const (ideal)}"),
        ("2", "3", "Combustor", "combustor", "heat_in", "q_in", "q_{in}", ["3"], r"P=\text{const}"),
        ("3", "4", "Turbine", "turbine", "work_out", "w_t", "w_t", ["4s", "4"], r"s=\text{const (ideal)}"),
        ("4", "1", "Heat sink", "cooler", "heat_out", "q_out", "q_{out}", ["1"], r"P=\text{const}"),
    ],
    "otto": [
        ("1", "2", "Compression", "compression", "work_in", "w_c", "w_{12}", ["2"], r"s=\text{const (ideal)}"),
        ("2", "3", "Heat addition", "heat", "heat_in", "q_in", "q_{in}", ["3"], r"v=\text{const}"),
        ("3", "4", "Power stroke", "expansion", "work_out", "w_t", "w_{34}", ["4"], r"s=\text{const (ideal)}"),
        ("4", "1", "Exhaust", "exhaust", "heat_out", "q_out", "q_{out}", ["1"], r"v=\text{const}"),
    ],
    "diesel": [
        ("1", "2", "Compression", "compression", "work_in", "w_c", "w_{12}", ["2"], r"s=\text{const (ideal)}"),
        ("2", "3", "Heat addition", "heat", "heat_in", "q_in", "q_{in}", ["3"], r"P=\text{const}"),
        ("3", "4", "Power stroke", "expansion", "work_out", "w_t", "w_{34}", ["4"], r"s=\text{const (ideal)}"),
        ("4", "1", "Exhaust", "exhaust", "heat_out", "q_out", "q_{out}", ["1"], r"v=\text{const}"),
    ],
    "refrigeration": [
        ("1", "2", "Compressor", "compressor", "work_in", "w_c", "w_c", ["2s", "2"], r"s=\text{const (ideal)}"),
        ("2", "3", "Condenser", "condenser", "heat_out", "q_H", "q_H", ["3"], r"P=\text{const}"),
        ("3", "4", "Valve", "valve", "throttle", None, None, ["4"], r"h=\text{const}"),
        ("4", "1", "Evaporator", "evaporator", "heat_in", "q_L", "q_L", ["1"], r"P=\text{const}"),
    ],
}

ETA_HEAT_KEY = {"rankine": "eta_boiler"}


def gathered(*lines: str) -> str:
    return r"\begin{gathered}" + r"\\[3pt]".join(l for l in lines if l) + r"\end{gathered}"


def _m(case: dict, key: str):
    return next((m for m in case["metrics"] if m["key"] == key), None)


def _v(case: dict, key: str):
    m = _m(case, key)
    return m["value"] if m else None


def _tex(case: dict, key: str) -> str:
    m = _m(case, key)
    return m["latex"] if m else ""


def _stages(cycle: str, case: dict) -> list[dict]:
    states = {s["id"]: s for s in case["states"]}
    mdot = _v(case, "m_dot")
    out = []
    for a, b, name, role, kind, key, sym, show, proc in STAGES[cycle]:
        eqs = []
        for sid in show:
            st = states.get(sid)
            if not st:
                continue
            for prop in ("x", "T", "h", "s"):
                if prop in st["steps"] and not st["steps"][prop].endswith(r"\text{(given)}"):
                    eqs.append(st["steps"][prop])
        val = _v(case, key) if key else 0.0
        if key:
            eqs.append(_tex(case, key))
        if cycle == "diesel" and key == "q_in" and _m(case, "w_23"):
            eqs.append(_tex(case, "w_23"))
        power = None
        if mdot and val is not None:
            power = mdot * val
            letter = r"\dot W" if kind.startswith("work") else r"\dot Q"
            eqs.append(rf"{letter}_{{{a}{b}}}=\dot m\,{sym or 'q'}={fmt(mdot)}\cdot{fmt(val)}={fmt(power)}\ kW")
        out.append({"from": a, "to": b, "name": name, "role": role, "kind": kind, "sym": sym,
                    "value": val, "power": power, "process": proc, "eqs": eqs})
    return out


def _carnot(cycle: str, result: dict, case: dict) -> list[dict]:
    states = case["states"]
    toK = (lambda t: t + K0) if result["units"]["T"] == "°C" else (lambda t: t)
    if cycle == "refrigeration":
        from .fluids import R134A
        TL = toK(next(s for s in states if s["id"] == "4")["T"])
        TH = toK(R134A.Tsat(next(s for s in states if s["id"] == "3")["P"]))
        cop_c = TL / (TH - TL)
        cop = _v(case, "cop")
        return [
            {"key": "cop_carnot", "label": "COP Carnot", "value": cop_c, "unit": "",
             "latex": rf"COP_{{Carnot}}=\frac{{T_L}}{{T_H-T_L}}=\frac{{{fmt(TL)}}}{{{fmt(TH)}-{fmt(TL)}}}={fmt(cop_c)}\quad(T_L=T_{{evap}},\ T_H=T_{{sat,cond}}\ \text{{in K}})"},
            {"key": "cop_ratio", "label": "COP / COP Carnot", "value": cop / cop_c, "unit": "",
             "latex": rf"\eta_{{II}}=\frac{{COP}}{{COP_{{Carnot}}}}=\frac{{{fmt(cop)}}}{{{fmt(cop_c)}}}={fmt(cop/cop_c)}"},
        ]
    hot = max(states, key=lambda s: s["T"])
    cold = min(states, key=lambda s: s["T"])
    TH, TL = toK(hot["T"]), toK(cold["T"])
    ec = 1 - TL / TH
    eta = _v(case, "eta_th")
    return [
        {"key": "eta_carnot", "label": "η Carnot", "value": ec, "unit": "",
         "latex": rf"\eta_{{Carnot}}=1-\frac{{T_L}}{{T_H}}=1-\frac{{T_{{{cold['id']}}}}}{{T_{{{hot['id']}}}}}=1-\frac{{{fmt(TL)}\,K}}{{{fmt(TH)}\,K}}={fmt(ec)}"},
        {"key": "eta_ratio", "label": "η / η Carnot", "value": eta / ec, "unit": "",
         "latex": rf"\eta_{{II}}=\frac{{\eta_{{th}}}}{{\eta_{{Carnot}}}}=\frac{{{fmt(eta)}}}{{{fmt(ec)}}}={fmt(eta/ec)}"},
    ]


def _plant(cycle: str, result: dict, case: dict, inputs: dict) -> list[dict]:
    out = []
    add = lambda key, label, value, unit, latex: out.append(
        {"key": key, "label": label, "value": value, "unit": unit, "latex": latex})
    mdot = _v(case, "m_dot")
    if cycle == "refrigeration":
        add("cop", "COP", _v(case, "cop"), "", gathered(_tex(case, "q_L"), _tex(case, "w_c"), _tex(case, "cop")))
        if mdot:
            add("m_dot", "ṁ R134a", mdot, "kg/s", gathered(_tex(case, "q_L"), _tex(case, "m_dot") or _tex(case, "Q_L_dot")))
            add("W_dot", "Compressor power", _v(case, "W_dot"), "kW", _tex(case, "W_dot"))
            add("Q_L_dot", "Cooling", mdot * _v(case, "q_L"), "kW", _tex(case, "Q_L_dot") or rf"\dot Q_L={fmt(mdot*_v(case,'q_L'))}\ kW")
            add("Q_H_dot", "Heat rejected", _v(case, "Q_H_dot"), "kW", _tex(case, "Q_H_dot"))
        return out + _carnot(cycle, result, case)

    work_in = "w_p" if cycle == "rankine" else "w_c"
    w_chain = gathered(_tex(case, "w_t"), _tex(case, work_in), _tex(case, "w_net"))
    fluid = {"rankine": "steam"}.get(cycle, "air")
    eta_key = ETA_HEAT_KEY.get(cycle, "eta_comb")
    eh = float(inputs.get(eta_key) or 1.0)
    LHV = inputs.get("LHV")
    if mdot:
        mdot_line = _tex(case, "m_dot") or rf"\dot m={fmt(mdot)}\ \tfrac{{kg}}{{s}}\ \text{{(given)}}"
        add("m_dot", f"ṁ {fluid}", mdot, "kg/s", gathered(w_chain, mdot_line))
        W = _v(case, "W_dot") or mdot * _v(case, "w_net")
        add("W_dot", "Net power", W, "kW", _tex(case, "W_dot") or rf"\dot W_{{net}}={fmt(W)}\ kW\ \text{{(given)}}")
        add("Q_dot_in", "Heat in", _v(case, "Q_dot_in"), "kW", gathered(_tex(case, "q_in"), _tex(case, "Q_dot_in")))
        qo = _v(case, "q_out")
        add("Q_dot_out", "Heat out", mdot * qo, "kW",
            gathered(_tex(case, "q_out"), rf"\dot Q_{{out}}=\dot m\,q_{{out}}={fmt(mdot)}\cdot{fmt(qo)}={fmt(mdot*qo)}\ kW"))
        if LHV:
            mf = _v(case, "m_fuel") or inputs.get("m_fuel")
            add("m_fuel", "ṁ fuel", mf, "kg/s",
                gathered(_tex(case, "Q_dot_in"), _tex(case, "m_fuel") or rf"\dot m_f={fmt(mf)}\ \tfrac{{kg}}{{s}}\ \text{{(given)}}"))
            add("fuel_h", "Fuel", mf * 3.6, "t/h", rf"{fmt(mf)}\ \tfrac{{kg}}{{s}}\times3.6={fmt(mf*3.6)}\ \tfrac{{t}}{{h}}")
    eta = _v(case, "eta_th")
    add("eta_th", "η cycle", eta, "", gathered(_tex(case, "w_net"), _tex(case, "q_in"), _tex(case, "eta_th")))
    eo = eta * eh
    heat_word = "boiler" if cycle == "rankine" else "comb"
    add("eta_overall", "η overall (fuel → work)", eo, "",
        gathered(rf"\eta_{{overall}}=\frac{{\dot W_{{net}}}}{{\dot m_f\,LHV}}=\eta_{{th}}\cdot\eta_{{{heat_word}}}",
                 rf"\eta_{{overall}}={fmt(eta)}\cdot{fmt(eh)}={fmt(eo)}"))
    return out + _carnot(cycle, result, case)


def _fuels(cycle: str, result: dict, inputs: dict) -> list[dict]:
    if cycle == "refrigeration":
        return []
    case = result["real"]
    Q = _v(case, "Q_dot_in")
    if not Q:
        return []
    eh = float(inputs.get(ETA_HEAT_KEY.get(cycle, "eta_comb")) or 1.0)
    rows = []
    for key, f in FUELS.items():
        mf = Q / (eh * f["LHV"])
        rows.append({
            "key": key, "name": f["name"], "LHV": f["LHV"], "CO2_factor": f["CO2"],
            "m_fuel": mf, "t_h": mf * 3.6, "CO2_t_h": mf * f["CO2"] * 3.6,
            "latex": gathered(
                rf"\dot m_f=\frac{{\dot Q_{{in}}}}{{\eta\,LHV}}=\frac{{{fmt(Q)}}}{{{fmt(eh)}\cdot{fmt(f['LHV'])}}}={fmt(mf)}\ \tfrac{{kg}}{{s}}={fmt(mf*3.6)}\ \tfrac{{t}}{{h}}",
                rf"\dot m_{{CO_2}}=\dot m_f\cdot{fmt(f['CO2'])}\ \tfrac{{kg\,CO_2}}{{kg}}={fmt(mf*f['CO2']*3.6)}\ \tfrac{{t}}{{h}}"),
        })
    return rows


def apply_fuel(inputs: dict) -> dict:
    """Fill LHV from the chosen fuel (unless 'custom')."""
    f = inputs.get("fuel")
    if f and f in FUELS:
        inputs = {**inputs, "LHV": FUELS[f]["LHV"]}
    return inputs


def enrich(cycle: str, result: dict, inputs: dict) -> dict:
    for case_name in ("ideal", "real"):
        case = result[case_name]
        case["stages"] = _stages(cycle, case)
        case["plant"] = _plant(cycle, result, case, inputs)
    result["fuels"] = _fuels(cycle, result, inputs)
    result["fuel_list"] = [{"key": k, **v} for k, v in FUELS.items()]
    return result
