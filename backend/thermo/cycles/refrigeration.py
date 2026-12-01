"""Vapour-compression refrigeration with R134a.

1 evaporator exit (sat. or superheated vapour) -> compressor -> 2
2 -> condenser -> 3 (sat. or subcooled liquid) -> expansion valve -> 4 (h4 = h3)
Units: P kPa, T °C.
"""
from __future__ import annotations

from ..core import CaseResult, CycleResult, InputError, Metric, State, fmt
from ..fluids import R134A

DEFAULTS = {"P_evap": 140.0, "P_cond": 800.0, "eta_c": 0.80,
            "superheat": 0.0, "subcool": 0.0, "Q_L": 10.0, "m_dot": None}


def _case(p: dict, ec: float, real: bool, light: bool = False) -> CaseResult:
    f = R134A
    Pe, Pc = p["P_evap"], p["P_cond"]
    se, sc = float(p["superheat"]), float(p["subcool"])
    sat_e = f.sat(Pe)
    if se > 0:
        s1 = f.state("1", "Compressor inlet", P=Pe, T=sat_e["T"] + se)
        s1.step("h", rf"h_1=h(P={fmt(Pe)}\,kPa,\ T={fmt(s1.T)}^\circ C)={fmt(s1.h)}\ \text{{(superheated)}}")
        s1.step("s", rf"s_1=s(P,T)={fmt(s1.s)}")
    else:
        s1 = f.state("1", "Compressor inlet", P=Pe, x=1.0)
        s1.step("h", rf"h_1=h_g@{fmt(Pe)}\,kPa={fmt(s1.h)}\ \tfrac{{kJ}}{{kg}}")
        s1.step("s", rf"s_1=s_g@{fmt(Pe)}\,kPa={fmt(s1.s)}")
        s1.step("x", r"x_1=1\ \text{(saturated vapour)}")
    s1.step("T", rf"T_1=T_{{sat}}@{fmt(Pe)}\,kPa{'+'+fmt(se) if se else ''}={fmt(s1.T)}^\circ C")

    s2s = f.state("2s", "Compressor exit, isentropic", P=Pc, s=s1.s)
    s2s.step("h", rf"h_{{2s}}=h(P={fmt(Pc)}\,kPa,\ s=s_1={fmt(s1.s)})={fmt(s2s.h)}\ \text{{(superheated table)}}")
    s2s.step("T", rf"T_{{2s}}=T(P,s)={fmt(s2s.T)}^\circ C")
    s2s.step("s", rf"s_{{2s}}=s_1={fmt(s1.s)}")
    h2 = s1.h + (s2s.h - s1.h) / ec
    s2 = f.state("2", "Condenser inlet", P=Pc, h=h2)
    s2.step("h", rf"h_2=h_1+\frac{{h_{{2s}}-h_1}}{{\eta_c}}={fmt(s1.h)}+\frac{{{fmt(s2s.h)}-{fmt(s1.h)}}}{{{fmt(ec)}}}={fmt(h2)}")
    s2.step("T", rf"T_2=T(P={fmt(Pc)},\ h={fmt(h2)})={fmt(s2.T)}^\circ C")
    s2.step("s", rf"s_2=s(P,h)={fmt(s2.s)}")

    sat_c = f.sat(Pc)
    if sc > 0:
        s3 = f.state("3", "Valve inlet", P=Pc, T=sat_c["T"] - sc)
        s3.step("h", rf"h_3\approx h(P={fmt(Pc)},\ T={fmt(s3.T)}^\circ C)={fmt(s3.h)}\ \text{{(subcooled)}}")
    else:
        s3 = f.state("3", "Valve inlet", P=Pc, x=0.0)
        s3.step("h", rf"h_3=h_f@{fmt(Pc)}\,kPa={fmt(s3.h)}")
        s3.step("x", r"x_3=0\ \text{(saturated liquid)}")
    s3.step("T", rf"T_3=T_{{sat}}@{fmt(Pc)}\,kPa{'-'+fmt(sc) if sc else ''}={fmt(s3.T)}^\circ C")
    s3.step("s", rf"s_3={fmt(s3.s)}")

    s4 = f.state("4", "Evaporator inlet", P=Pe, h=s3.h)
    s4.step("h", rf"h_4=h_3={fmt(s3.h)}\ \text{{(throttling)}}")
    s4.step("x", rf"x_4=\frac{{h_4-h_f}}{{h_{{fg}}}}=\frac{{{fmt(s3.h)}-{fmt(sat_e['hf'])}}}{{{fmt(sat_e['hfg'])}}}={fmt(s4.x)}")
    s4.step("s", rf"s_4=s_f+x_4s_{{fg}}={fmt(s4.s)}")
    s4.step("T", rf"T_4=T_{{sat}}@{fmt(Pe)}\,kPa={fmt(s4.T)}^\circ C")

    if not real:
        s2 = s2s
        s2.id, s2.label = "2", "Condenser inlet"
        s2.steps = {k: v.replace("{2s}", "2") for k, v in s2.steps.items()}
        s2.step("s", rf"s_2=s_1={fmt(s1.s)}")
    states = [s1, s2s, s2, s3, s4] if real else [s1, s2, s3, s4]
    for st in states:
        st.step("P", rf"P_{{{st.id}}}={fmt(st.P)}\ kPa")
        st.step("v", rf"v_{{{st.id}}}=v(P,h)={fmt(st.v, 5)}")

    qL = s1.h - s4.h
    qH = s2.h - s3.h
    w = s2.h - s1.h
    cop = qL / w
    m = [
        Metric("cop", "COP", cop, "", rf"COP_R=\frac{{q_L}}{{w_c}}=\frac{{{fmt(qL)}}}{{{fmt(w)}}}={fmt(cop)}"),
        Metric("q_L", "q L", qL, "kJ/kg", rf"q_L=h_1-h_4={fmt(s1.h)}-{fmt(s4.h)}={fmt(qL)}"),
        Metric("q_H", "q H", qH, "kJ/kg", rf"q_H=h_2-h_3={fmt(s2.h)}-{fmt(s3.h)}={fmt(qH)}"),
        Metric("w_c", "w compressor", w, "kJ/kg", rf"w_c=h_2-h_1={fmt(s2.h)}-{fmt(s1.h)}={fmt(w)}"),
        Metric("cop_hp", "COP heat pump", qH / w, "", rf"COP_{{HP}}=\frac{{q_H}}{{w_c}}={fmt(qH/w)}"),
    ]
    if p.get("Q_L") or p.get("m_dot"):
        if p.get("m_dot"):
            md = float(p["m_dot"])
            QL = md * qL
            m.append(Metric("Q_L_dot", "Cooling load", QL, "kW", rf"\dot Q_L=\dot m\,q_L={fmt(md)}\cdot{fmt(qL)}={fmt(QL)}\ kW"))
        else:
            QL = float(p["Q_L"])
            md = QL / qL
            m.append(Metric("m_dot", "ṁ R134a", md, "kg/s", rf"\dot m=\frac{{\dot Q_L}}{{q_L}}=\frac{{{fmt(QL)}}}{{{fmt(qL)}}}={fmt(md)}\ \tfrac{{kg}}{{s}}"))
        m.append(Metric("W_dot", "Compressor power", md * w, "kW", rf"\dot W_c=\dot m\,w_c={fmt(md)}\cdot{fmt(w)}={fmt(md*w)}\ kW"))
        m.append(Metric("Q_H_dot", "Heat rejected", md * qH, "kW", rf"\dot Q_H=\dot m\,q_H={fmt(md*qH)}\ kW"))
        m.append(Metric("tons", "Capacity", QL / 3.517, "ton", rf"\frac{{{fmt(QL)}}}{{3.517}}={fmt(QL/3.517)}\ \text{{tons}}"))

    if light:
        return CaseResult(states, m, [])
    paths = [
        {"from": "1", "to": "2", "kind": "compressor", "T": [s1.T, s2.T], "s": [s1.s, s2.s], "P": [s1.P, s2.P], "h": [s1.h, s2.h]},
        {"from": "2", "to": "3", "kind": "heat_out", **f.isobar(Pc, s2.h, s3.h)},
        {"from": "3", "to": "4", "kind": "valve", "T": [s3.T, s4.T], "s": [s3.s, s4.s], "P": [s3.P, s4.P], "h": [s3.h, s4.h]},
        {"from": "4", "to": "1", "kind": "heat_in", **f.isobar(Pe, s4.h, s1.h)},
    ]
    return CaseResult(states, m, paths)


def solve(inputs: dict) -> CycleResult:
    p = {**DEFAULTS, **{k: v for k, v in inputs.items() if v is not None}}
    # allow temperatures instead of pressures
    if inputs.get("T_evap") is not None:
        p["P_evap"] = R134A.Psat(float(inputs["T_evap"]))
    if inputs.get("T_cond") is not None:
        p["P_cond"] = R134A.Psat(float(inputs["T_cond"]))
    p["P_evap"], p["P_cond"] = float(p["P_evap"]), float(p["P_cond"])
    if not p["P_evap"] < p["P_cond"]:
        raise InputError("Condenser pressure must be above evaporator pressure.")
    if p["P_cond"] >= R134A.Pcrit:
        raise InputError("Condenser pressure is above the R134a critical point (4059 kPa).")
    if not 0 < float(p["eta_c"]) <= 1:
        raise InputError("eta_c must be between 0 and 1.")
    if inputs.get("m_dot"):
        p["Q_L"] = None
    return CycleResult("refrigeration", {"P": "kPa", "T": "°C"},
                       _case(p, 1.0, False), _case(p, float(p["eta_c"]), True),
                       dome=R134A.dome())
