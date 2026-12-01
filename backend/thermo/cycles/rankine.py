"""Simple Rankine cycle: pump 1-2, boiler 2-3, turbine 3-4, condenser 4-1.

Units: P kPa, T °C, h kJ/kg, s kJ/kg.K, v m3/kg.
"""
from __future__ import annotations

from ..core import CaseResult, CycleResult, InputError, Metric, State, flow_metrics, fmt
from ..fluids import WATER

DEFAULTS = {
    "P_high": 10000.0, "P_low": 10.0, "T_high": 550.0,
    "eta_pump": 0.80, "eta_turbine": 0.85, "eta_boiler": 0.90,
    "LHV": 42000.0, "W_net": 100000.0, "m_dot": None, "m_fuel": None,
}


def _case(p: dict, eta_p: float, eta_t: float, real: bool, light: bool = False) -> CaseResult:
    w = WATER
    Ph, Pl = p["P_high"], p["P_low"]
    states: list[State] = []

    # 1: saturated liquid leaving the condenser
    sat_l = w.sat(Pl)
    s1 = w.state("1", "Pump inlet", P=Pl, x=0.0)
    s1.step("T", rf"T_1=T_{{sat}}@{fmt(Pl)}\,kPa={fmt(s1.T)}^\circ C")
    s1.step("h", rf"h_1=h_f@{fmt(Pl)}\,kPa={fmt(s1.h)}\ \tfrac{{kJ}}{{kg}}")
    s1.step("s", rf"s_1=s_f@{fmt(Pl)}\,kPa={fmt(s1.s)}\ \tfrac{{kJ}}{{kg\,K}}")
    s1.step("v", rf"v_1=v_f@{fmt(Pl)}\,kPa={fmt(s1.v, 6)}\ \tfrac{{m^3}}{{kg}}")
    s1.step("x", r"x_1=0\ \text{(saturated liquid)}")
    states.append(s1)

    # 2s / 2: pump
    wp_s = s1.v * (Ph - Pl)
    h2s = s1.h + wp_s
    s2s = w.state("2s", "Pump exit, isentropic", P=Ph, s=s1.s)
    s2s.h = h2s  # course method: v dP
    s2s.step("h", rf"h_{{2s}}=h_1+v_1(P_2-P_1)={fmt(s1.h)}+{fmt(s1.v,6)}\,({fmt(Ph)}-{fmt(Pl)})={fmt(h2s)}\ \tfrac{{kJ}}{{kg}}")
    s2s.step("s", rf"s_{{2s}}=s_1={fmt(s1.s)}")
    h2 = s1.h + wp_s / eta_p
    s2 = w.state("2", "Boiler inlet", P=Ph, h=h2)
    s2.step("h", rf"h_2=h_1+\frac{{h_{{2s}}-h_1}}{{\eta_p}}={fmt(s1.h)}+\frac{{{fmt(h2s)}-{fmt(s1.h)}}}{{{fmt(eta_p)}}}={fmt(h2)}\ \tfrac{{kJ}}{{kg}}")
    s2.step("T", rf"T_2=T(P={fmt(Ph)}\,kPa,\ h={fmt(h2)})={fmt(s2.T)}^\circ C\ \text{{(compressed liquid)}}")
    s2.step("s", rf"s_2=s(P={fmt(Ph)}\,kPa,\ h={fmt(h2)})={fmt(s2.s)}")
    if real:
        states.append(s2s)
    else:
        s2 = s2s
        s2.id, s2.label = "2", "Boiler inlet"
        s2.T = w.state("x", P=Ph, h=h2s).T
        s2.step("T", rf"T_2=T(P={fmt(Ph)}\,kPa,\ h={fmt(h2s)})={fmt(s2.T)}^\circ C")
    states.append(s2)

    # 3: boiler exit
    Tsat_h = w.Tsat(Ph) if Ph < w.Pcrit else None
    if p.get("T_high") in (None, ""):
        if Tsat_h is None:
            raise InputError("Supercritical boiler pressure needs a turbine inlet temperature.")
        s3 = w.state("3", "Turbine inlet", P=Ph, x=1.0)
        s3.step("h", rf"h_3=h_g@{fmt(Ph)}\,kPa={fmt(s3.h)}")
        s3.step("s", rf"s_3=s_g@{fmt(Ph)}\,kPa={fmt(s3.s)}")
    else:
        T3 = float(p["T_high"])
        if Tsat_h is not None and T3 < Tsat_h - 1e-6:
            raise InputError(f"Turbine inlet T ({T3:.1f} °C) is below saturation at {Ph:g} kPa ({Tsat_h:.2f} °C).")
        if Tsat_h is not None and abs(T3 - Tsat_h) < 1e-3:
            s3 = w.state("3", "Turbine inlet", P=Ph, x=1.0)
        else:
            s3 = w.state("3", "Turbine inlet", P=Ph, T=T3)
        s3.step("h", rf"h_3=h(P={fmt(Ph)}\,kPa,\ T={fmt(T3)}^\circ C)={fmt(s3.h)}\ \tfrac{{kJ}}{{kg}}\ \text{{(superheated table)}}")
        s3.step("s", rf"s_3=s(P={fmt(Ph)}\,kPa,\ T={fmt(T3)}^\circ C)={fmt(s3.s)}\ \tfrac{{kJ}}{{kg\,K}}")
    s3.step("v", rf"v_3=v(P,T)={fmt(s3.v, 5)}")
    states.append(s3)

    # 4s / 4: turbine
    s4s = w.state("4s", "Turbine exit, isentropic", P=Pl, s=s3.s)
    if s4s.x is not None:
        s4s.step("x", rf"x_{{4s}}=\frac{{s_3-s_f}}{{s_{{fg}}}}=\frac{{{fmt(s3.s)}-{fmt(sat_l['sf'])}}}{{{fmt(sat_l['sfg'])}}}={fmt(s4s.x)}")
        s4s.step("h", rf"h_{{4s}}=h_f+x_{{4s}}h_{{fg}}={fmt(sat_l['hf'])}+{fmt(s4s.x)}\cdot{fmt(sat_l['hfg'])}={fmt(s4s.h)}")
    else:
        s4s.step("h", rf"h_{{4s}}=h(P={fmt(Pl)},\ s={fmt(s3.s)})={fmt(s4s.h)}\ \text{{(superheated)}}")
    s4s.step("s", rf"s_{{4s}}=s_3={fmt(s3.s)}")
    h4 = s3.h - eta_t * (s3.h - s4s.h)
    s4 = w.state("4", "Condenser inlet", P=Pl, h=h4)
    s4.step("h", rf"h_4=h_3-\eta_t(h_3-h_{{4s}})={fmt(s3.h)}-{fmt(eta_t)}({fmt(s3.h)}-{fmt(s4s.h)})={fmt(h4)}")
    if s4.x is not None:
        s4.step("x", rf"x_4=\frac{{h_4-h_f}}{{h_{{fg}}}}=\frac{{{fmt(h4)}-{fmt(sat_l['hf'])}}}{{{fmt(sat_l['hfg'])}}}={fmt(s4.x)}")
        s4.step("s", rf"s_4=s_f+x_4s_{{fg}}={fmt(sat_l['sf'])}+{fmt(s4.x)}\cdot{fmt(sat_l['sfg'])}={fmt(s4.s)}")
    s4.step("T", rf"T_4=T_{{sat}}@{fmt(Pl)}\,kPa={fmt(s4.T)}^\circ C" if s4.x is not None else rf"T_4=T(P,h)={fmt(s4.T)}")
    if real:
        states.append(s4s)
    else:
        s4 = s4s
        s4.id, s4.label = "4", "Condenser inlet"
        s4.steps = {k.replace("{4s}", "4"): v.replace("{4s}", "4") for k, v in s4s.steps.items()}
    states.append(s4)

    for st in states:
        st.step("P", rf"P_{{{st.id}}}={fmt(st.P)}\ kPa\ \text{{(given)}}")
        if "T" not in st.steps:
            given = st.id == "3" and p.get("T_high") not in (None, "")
            st.steps["T"] = (rf"T_{{{st.id}}}={fmt(st.T)}^\circ C\ \text{{(given)}}" if given
                             else rf"T_{{{st.id}}}=T(P={fmt(st.P)}\,kPa,\ h={fmt(st.h)})={fmt(st.T)}^\circ C")
        if "v" not in st.steps:
            st.steps["v"] = rf"v_{{{st.id}}}=v(P,h)={fmt(st.v, 6)}\ \tfrac{{m^3}}{{kg}}"

    # energy balance
    wp = s2.h - s1.h
    wt = s3.h - s4.h
    qin = s3.h - s2.h
    qout = s4.h - s1.h
    wnet = wt - wp
    eta = wnet / qin
    bwr = wp / wt
    m = [
        Metric("eta_th", "η thermal", eta, "",
               rf"\eta_{{th}}=\frac{{w_{{net}}}}{{q_{{in}}}}=\frac{{{fmt(wnet)}}}{{{fmt(qin)}}}={fmt(eta)}"),
        Metric("w_net", "w net", wnet, "kJ/kg",
               rf"w_{{net}}=w_t-w_p={fmt(wt)}-{fmt(wp)}={fmt(wnet)}"),
        Metric("w_t", "w turbine", wt, "kJ/kg", rf"w_t=h_3-h_4={fmt(s3.h)}-{fmt(s4.h)}={fmt(wt)}"),
        Metric("w_p", "w pump", wp, "kJ/kg", rf"w_p=h_2-h_1={fmt(s2.h)}-{fmt(s1.h)}={fmt(wp)}"),
        Metric("q_in", "q in", qin, "kJ/kg", rf"q_{{in}}=h_3-h_2={fmt(s3.h)}-{fmt(s2.h)}={fmt(qin)}"),
        Metric("q_out", "q out", qout, "kJ/kg", rf"q_{{out}}=h_4-h_1={fmt(s4.h)}-{fmt(s1.h)}={fmt(qout)}"),
        Metric("bwr", "Back work ratio", bwr, "", rf"r_{{bw}}=\frac{{w_p}}{{w_t}}=\frac{{{fmt(wp)}}}{{{fmt(wt)}}}={fmt(bwr)}"),
    ]
    m += flow_metrics(wnet, qin, W_dot=p.get("W_net"), m_dot=p.get("m_dot"),
                      eta_heat=p["eta_boiler"], LHV=p.get("LHV"),
                      m_fuel=p.get("m_fuel"), fluid_word="steam")

    if light:
        return CaseResult(states, m, [])
    paths = [
        {"from": "1", "to": "2", "kind": "pump", **_line(s1, s2)},
        {"from": "2", "to": "3", "kind": "heat_in", **w.isobar(Ph, s2.h, s3.h)},
        {"from": "3", "to": "4", "kind": "turbine", **_line(s3, s4)},
        {"from": "4", "to": "1", "kind": "heat_out", **w.isobar(Pl, s4.h, s1.h)},
    ]
    return CaseResult(states, m, paths)


def _line(a: State, b: State) -> dict:
    return {"T": [a.T, b.T], "s": [a.s, b.s], "P": [a.P, b.P], "h": [a.h, b.h]}


def solve(inputs: dict) -> CycleResult:
    p = {**DEFAULTS, **{k: v for k, v in inputs.items() if v is not None}}
    for k in ("P_high", "P_low"):
        p[k] = float(p[k])
    if not p["P_low"] < p["P_high"]:
        raise InputError("Boiler pressure must be above condenser pressure.")
    if p["P_low"] <= WATER.Ptrip:
        raise InputError("Condenser pressure is below the triple point.")
    for k in ("eta_pump", "eta_turbine", "eta_boiler"):
        if not 0 < float(p[k]) <= 1:
            raise InputError(f"{k} must be between 0 and 1.")
    # only one scale input is used: W_net > m_dot > m_fuel
    if inputs.get("m_dot") or inputs.get("m_fuel"):
        if not inputs.get("W_net"):
            p["W_net"] = None
    ideal = _case(p, 1.0, 1.0, real=False)
    real = _case(p, float(p["eta_pump"]), float(p["eta_turbine"]), real=True)
    warn = []
    x4 = real.states[-1].x
    if x4 is not None and x4 < 0.88:
        warn.append(f"Turbine exit quality {x4:.3f} is below 0.88: blade erosion risk.")
    return CycleResult("rankine", {"P": "kPa", "T": "°C"}, ideal, real,
                       dome=WATER.dome(), warnings=warn)
