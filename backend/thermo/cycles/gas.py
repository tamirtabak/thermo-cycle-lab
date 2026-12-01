"""Air-standard gas cycles with constant specific heats: Brayton, Otto, Diesel.

Units: P kPa, T K, v m3/kg, h and u kJ/kg (zero at 0 K), s kJ/kg.K relative to
298.15 K and 100 kPa. Real cases apply isentropic efficiencies to the
compression and expansion processes.
"""
from __future__ import annotations

from ..core import CaseResult, CycleResult, InputError, Metric, State, flow_metrics, fmt
from ..fluids import IdealGas, gas_from_inputs

GAS_DEFAULTS = {"gas": "air", "cp": None, "k": None, "LHV": 42000.0,
                "W_net": None, "m_dot": None, "m_fuel": None, "eta_comb": 1.0}


def _gas(p: dict) -> IdealGas:
    g = gas_from_inputs(p.get("gas") or "air", p.get("cp"), p.get("k"))
    if not 1.0 < g.k < 2.0 or g.cp <= 0:
        raise InputError("Gas needs cp > 0 and 1 < k < 2.")
    return g


def _check_eta(p: dict, *keys: str) -> None:
    for k in keys:
        if not 0 < float(p[k]) <= 1:
            raise InputError(f"{k} must be between 0 and 1.")


def _gas_note(g: IdealGas) -> str:
    return rf"c_p={fmt(g.cp)},\ c_v={fmt(g.cv)},\ k={fmt(g.k)},\ R={fmt(g.R)}\ \tfrac{{kJ}}{{kg\,K}}"


def _common_steps(g: IdealGas, st: State) -> None:
    st.step("v", rf"v_{{{st.id}}}=\frac{{RT_{{{st.id}}}}}{{P_{{{st.id}}}}}=\frac{{{fmt(g.R)}\cdot{fmt(st.T)}}}{{{fmt(st.P)}}}={fmt(st.v, 5)}\ \tfrac{{m^3}}{{kg}}")
    st.step("h", rf"h_{{{st.id}}}=c_pT_{{{st.id}}}={fmt(g.cp)}\cdot{fmt(st.T)}={fmt(st.h)}\ \tfrac{{kJ}}{{kg}}")
    st.step("u", rf"u_{{{st.id}}}=c_vT_{{{st.id}}}={fmt(g.cv)}\cdot{fmt(st.T)}={fmt(st.u)}")
    st.step("s", rf"s_{{{st.id}}}=c_p\ln\frac{{T}}{{298.15}}-R\ln\frac{{P}}{{100}}={fmt(g.cp)}\ln\frac{{{fmt(st.T)}}}{{298.15}}-{fmt(g.R)}\ln\frac{{{fmt(st.P)}}}{{100}}={fmt(st.s)}")


def _finish(g: IdealGas, states: list[State]) -> None:
    for st in states:
        _common_steps(g, st)


def _scale_inputs(inputs: dict, p: dict) -> None:
    if (inputs.get("m_dot") or inputs.get("m_fuel")) and not inputs.get("W_net"):
        p["W_net"] = None


# --------------------------------------------------------------------------
# Brayton
# --------------------------------------------------------------------------
BRAYTON_DEFAULTS = {**GAS_DEFAULTS, "P1": 100.0, "T1": 300.0, "rp": 10.0,
                    "P2": None, "T3": 1400.0, "eta_c": 0.85, "eta_t": 0.88,
                    "eta_comb": 0.98, "W_net": 50000.0}


def _brayton_case(p: dict, g: IdealGas, ec: float, et: float, real: bool) -> CaseResult:
    k, cp = g.k, g.cp
    P1, T1, T3 = float(p["P1"]), float(p["T1"]), float(p["T3"])
    rp = float(p["P2"]) / P1 if p.get("P2") else float(p["rp"])
    P2 = P1 * rp
    e = (k - 1) / k
    s1 = g.state("1", "Compressor inlet", T1, P1)
    s1.step("T", rf"T_1={fmt(T1)}\ K\ \text{{(given)}}")
    T2s = T1 * rp ** e
    s2s = g.state("2s", "Compressor exit, isentropic", T2s, P2)
    s2s.step("T", rf"T_{{2s}}=T_1\,r_p^{{\frac{{k-1}}{{k}}}}={fmt(T1)}\cdot{fmt(rp)}^{{{fmt(e)}}}={fmt(T2s)}\ K")
    T2 = T1 + (T2s - T1) / ec
    s2 = g.state("2", "Combustor inlet", T2, P2)
    s2.step("T", rf"T_2=T_1+\frac{{T_{{2s}}-T_1}}{{\eta_c}}={fmt(T1)}+\frac{{{fmt(T2s)}-{fmt(T1)}}}{{{fmt(ec)}}}={fmt(T2)}\ K")
    if T3 <= T2:
        raise InputError(f"Turbine inlet T ({T3:g} K) must exceed compressor exit T ({T2:.1f} K).")
    s3 = g.state("3", "Turbine inlet", T3, P2)
    s3.step("T", rf"T_3={fmt(T3)}\ K\ \text{{(given)}}")
    T4s = T3 * (1 / rp) ** e
    s4s = g.state("4s", "Turbine exit, isentropic", T4s, P1)
    s4s.step("T", rf"T_{{4s}}=T_3\left(\frac{{1}}{{r_p}}\right)^{{\frac{{k-1}}{{k}}}}={fmt(T3)}\cdot{fmt(1/rp)}^{{{fmt(e)}}}={fmt(T4s)}\ K")
    T4 = T3 - et * (T3 - T4s)
    s4 = g.state("4", "Turbine exit", T4, P1)
    s4.step("T", rf"T_4=T_3-\eta_t(T_3-T_{{4s}})={fmt(T3)}-{fmt(et)}({fmt(T3)}-{fmt(T4s)})={fmt(T4)}\ K")
    for st, txt in ((s1, rf"P_1={fmt(P1)}\ kPa\ \text{{(given)}}"),
                    (s2s, rf"P_2=r_pP_1={fmt(rp)}\cdot{fmt(P1)}={fmt(P2)}\ kPa"),
                    (s2, rf"P_2={fmt(P2)}\ kPa"), (s3, rf"P_3=P_2={fmt(P2)}\ kPa"),
                    (s4s, rf"P_4=P_1={fmt(P1)}\ kPa"), (s4, rf"P_4=P_1={fmt(P1)}\ kPa")):
        st.step("P", txt)
    states = [s1, s2s, s2, s3, s4s, s4] if real else [s1, s2, s3, s4]
    _finish(g, states)

    wc, wt = cp * (T2 - T1), cp * (T3 - T4)
    qin, qout = cp * (T3 - T2), cp * (T4 - T1)
    wnet = wt - wc
    m = [
        Metric("eta_th", "η thermal", wnet / qin, "", rf"\eta_{{th}}=\frac{{w_{{net}}}}{{q_{{in}}}}=\frac{{{fmt(wnet)}}}{{{fmt(qin)}}}={fmt(wnet/qin)}"),
        Metric("w_net", "w net", wnet, "kJ/kg", rf"w_{{net}}=w_t-w_c={fmt(wt)}-{fmt(wc)}={fmt(wnet)}"),
        Metric("w_t", "w turbine", wt, "kJ/kg", rf"w_t=c_p(T_3-T_4)={fmt(cp)}({fmt(T3)}-{fmt(T4)})={fmt(wt)}"),
        Metric("w_c", "w compressor", wc, "kJ/kg", rf"w_c=c_p(T_2-T_1)={fmt(cp)}({fmt(T2)}-{fmt(T1)})={fmt(wc)}"),
        Metric("q_in", "q in", qin, "kJ/kg", rf"q_{{in}}=c_p(T_3-T_2)={fmt(cp)}({fmt(T3)}-{fmt(T2)})={fmt(qin)}"),
        Metric("q_out", "q out", qout, "kJ/kg", rf"q_{{out}}=c_p(T_4-T_1)={fmt(cp)}({fmt(T4)}-{fmt(T1)})={fmt(qout)}"),
        Metric("bwr", "Back work ratio", wc / wt, "", rf"r_{{bw}}=\frac{{w_c}}{{w_t}}=\frac{{{fmt(wc)}}}{{{fmt(wt)}}}={fmt(wc/wt)}"),
        Metric("gas", "Gas", None, "", _gas_note(g)),
    ]
    if not real:
        m.insert(1, Metric("eta_formula", "η check", 1 - rp ** -e, "",
                           rf"\eta=1-\frac{{1}}{{r_p^{{(k-1)/k}}}}=1-\frac{{1}}{{{fmt(rp)}^{{{fmt(e)}}}}}={fmt(1-rp**-e)}"))
    m += flow_metrics(wnet, qin, W_dot=p.get("W_net"), m_dot=p.get("m_dot"),
                      eta_heat=float(p["eta_comb"]), LHV=p.get("LHV"),
                      m_fuel=p.get("m_fuel"), fluid_word="air", heat_word="comb")
    paths = [
        {"from": "1", "to": "2", "kind": "compressor", **g.path(s1, s2, "line")},
        {"from": "2", "to": "3", "kind": "heat_in", **g.path(s2, s3, "P")},
        {"from": "3", "to": "4", "kind": "turbine", **g.path(s3, s4, "line")},
        {"from": "4", "to": "1", "kind": "heat_out", **g.path(s4, s1, "P")},
    ]
    return CaseResult(states, m, paths)


def solve_brayton(inputs: dict) -> CycleResult:
    p = {**BRAYTON_DEFAULTS, **{k: v for k, v in inputs.items() if v is not None}}
    _scale_inputs(inputs, p)
    _check_eta(p, "eta_c", "eta_t", "eta_comb")
    g = _gas(p)
    rp = float(p["P2"]) / float(p["P1"]) if p.get("P2") else float(p["rp"])
    if rp <= 1:
        raise InputError("Pressure ratio must be above 1.")
    return CycleResult("brayton", {"P": "kPa", "T": "K"},
                       _brayton_case(p, g, 1.0, 1.0, False),
                       _brayton_case(p, g, float(p["eta_c"]), float(p["eta_t"]), True))


# --------------------------------------------------------------------------
# Otto and Diesel (closed piston cycles, per kg of air)
# --------------------------------------------------------------------------
PISTON_DEFAULTS = {**GAS_DEFAULTS, "P1": 100.0, "T1": 300.0, "r": 8.0,
                   "T3": None, "q_in": 1800.0, "eta_c": 1.0, "eta_e": 1.0,
                   "rc": 2.0}


def _piston_case(kind: str, p: dict, g: IdealGas, ec: float, ee: float, real: bool) -> CaseResult:
    k, cp, cv, R = g.k, g.cp, g.cv, g.R
    P1, T1, r = float(p["P1"]), float(p["T1"]), float(p["r"])
    s1 = g.state("1", "BDC, start of compression", T1, P1)
    s1.step("T", rf"T_1={fmt(T1)}\ K\ \text{{(given)}}")
    s1.step("P", rf"P_1={fmt(P1)}\ kPa\ \text{{(given)}}")
    v1 = s1.v
    v2 = v1 / r
    T2s = T1 * r ** (k - 1)
    T2 = T1 + (T2s - T1) / ec
    s2 = g.state("2", "TDC, end of compression", T2, R * T2 / v2)
    if real and ec < 1:
        s2.step("T", rf"T_{{2s}}=T_1r^{{k-1}}={fmt(T1)}\cdot{fmt(r)}^{{{fmt(k-1)}}}={fmt(T2s)}\\T_2=T_1+\frac{{T_{{2s}}-T_1}}{{\eta_c}}={fmt(T2)}\ K")
    else:
        s2.step("T", rf"T_2=T_1r^{{k-1}}={fmt(T1)}\cdot{fmt(r)}^{{{fmt(k-1)}}}={fmt(T2)}\ K")
    s2.step("P", rf"P_2=\frac{{RT_2}}{{v_2}},\ v_2=\frac{{v_1}}{{r}}={fmt(v2,5)}\Rightarrow P_2={fmt(s2.P)}\ kPa")

    if kind == "otto":
        if p.get("T3"):
            T3 = float(p["T3"])
            t3 = rf"T_3={fmt(T3)}\ K\ \text{{(given)}}"
        else:
            T3 = T2 + float(p["q_in"]) / cv
            t3 = rf"T_3=T_2+\frac{{q_{{in}}}}{{c_v}}={fmt(T2)}+\frac{{{fmt(float(p['q_in']))}}}{{{fmt(cv)}}}={fmt(T3)}\ K"
        if T3 <= T2:
            raise InputError("Peak temperature must exceed end-of-compression temperature.")
        v3 = v2
        s3 = g.state("3", "TDC, end of heat addition", T3, R * T3 / v3)
        s3.step("T", t3)
        s3.step("P", rf"P_3=P_2\frac{{T_3}}{{T_2}}={fmt(s2.P)}\cdot\frac{{{fmt(T3)}}}{{{fmt(T2)}}}={fmt(s3.P)}\ kPa")
        qin = cv * (T3 - T2)
        qin_tx = rf"q_{{in}}=c_v(T_3-T_2)={fmt(cv)}({fmt(T3)}-{fmt(T2)})={fmt(qin)}"
        exp_ratio = r
    else:
        if p.get("T3"):
            T3 = float(p["T3"])
            rc = T3 / T2
            t3 = rf"T_3={fmt(T3)}\ K\ \text{{(given)}},\ \ \varphi=\frac{{T_3}}{{T_2}}={fmt(rc)}"
        else:
            rc = float(p["rc"])
            T3 = T2 * rc
            t3 = rf"T_3=T_2\varphi={fmt(T2)}\cdot{fmt(rc)}={fmt(T3)}\ K"
        if rc <= 1 or rc >= r:
            raise InputError("Cut-off ratio must be between 1 and the compression ratio.")
        v3 = v2 * rc
        s3 = g.state("3", "End of heat addition", T3, s2.P)
        s3.step("T", t3)
        s3.step("P", rf"P_3=P_2={fmt(s2.P)}\ kPa")
        qin = cp * (T3 - T2)
        qin_tx = rf"q_{{in}}=c_p(T_3-T_2)={fmt(cp)}({fmt(T3)}-{fmt(T2)})={fmt(qin)}"
        exp_ratio = r / rc
        extra_w = Metric("w_23", "w heat addition", R * (T3 - T2), "kJ/kg", rf"w_{{23}}=P_2(v_3-v_2)=R(T_3-T_2)={fmt(R)}({fmt(T3)}-{fmt(T2)})={fmt(R*(T3-T2))}")

    T4s = T3 * (1 / exp_ratio) ** (k - 1)
    T4 = T3 - ee * (T3 - T4s)
    s4 = g.state("4", "BDC, end of expansion", T4, R * T4 / v1)
    ratio_tx = r"\frac{1}{r}" if kind == "otto" else r"\frac{\varphi}{r}"
    if real and ee < 1:
        s4.step("T", rf"T_{{4s}}=T_3\left({ratio_tx}\right)^{{k-1}}={fmt(T4s)}\\T_4=T_3-\eta_e(T_3-T_{{4s}})={fmt(T4)}\ K")
    else:
        s4.step("T", rf"T_4=T_3\left({ratio_tx}\right)^{{k-1}}={fmt(T3)}\cdot{fmt(1/exp_ratio)}^{{{fmt(k-1)}}}={fmt(T4)}\ K")
    s4.step("P", rf"P_4=P_1\frac{{T_4}}{{T_1}}={fmt(P1)}\cdot\frac{{{fmt(T4)}}}{{{fmt(T1)}}}={fmt(s4.P)}\ kPa")
    states = [s1, s2, s3, s4]
    _finish(g, states)

    qout = cv * (T4 - T1)
    wnet = qin - qout
    if kind == "otto":
        extra_w = None
    eta = wnet / qin
    mep = wnet / (v1 - v2)
    m = [
        Metric("eta_th", "η thermal", eta, "", rf"\eta_{{th}}=1-\frac{{q_{{out}}}}{{q_{{in}}}}=1-\frac{{{fmt(qout)}}}{{{fmt(qin)}}}={fmt(eta)}"),
        Metric("w_net", "w net", wnet, "kJ/kg", rf"w_{{net}}=q_{{in}}-q_{{out}}={fmt(qin)}-{fmt(qout)}={fmt(wnet)}"),
        Metric("q_in", "q in", qin, "kJ/kg", qin_tx),
        Metric("q_out", "q out", qout, "kJ/kg", rf"q_{{out}}=c_v(T_4-T_1)={fmt(cv)}({fmt(T4)}-{fmt(T1)})={fmt(qout)}"),
        Metric("w_c", "w compression", cv * (T2 - T1), "kJ/kg", rf"w_{{12}}=u_2-u_1=c_v(T_2-T_1)={fmt(cv)}({fmt(T2)}-{fmt(T1)})={fmt(cv*(T2-T1))}"),
        Metric("w_t", "w expansion", cv * (T3 - T4), "kJ/kg", rf"w_{{34}}=u_3-u_4=c_v(T_3-T_4)={fmt(cv)}({fmt(T3)}-{fmt(T4)})={fmt(cv*(T3-T4))}"),
        Metric("mep", "MEP", mep, "kPa", rf"MEP=\frac{{w_{{net}}}}{{v_1-v_2}}=\frac{{{fmt(wnet)}}}{{{fmt(v1,5)}-{fmt(v2,5)}}}={fmt(mep)}\ kPa"),
        Metric("T_max", "T max", T3, "K", rf"T_{{max}}=T_3={fmt(T3)}\ K"),
        Metric("gas", "Gas", None, "", _gas_note(g)),
    ]
    if extra_w:
        m.append(extra_w)
    if not real:
        if kind == "otto":
            ef = 1 - r ** (1 - k)
            m.insert(1, Metric("eta_formula", "η check", ef, "", rf"\eta=1-\frac{{1}}{{r^{{k-1}}}}=1-\frac{{1}}{{{fmt(r)}^{{{fmt(k-1)}}}}}={fmt(ef)}"))
        else:
            ef = 1 - r ** (1 - k) * (rc ** k - 1) / (k * (rc - 1))
            m.insert(1, Metric("eta_formula", "η check", ef, "", rf"\eta=1-\frac{{1}}{{r^{{k-1}}}}\frac{{\varphi^k-1}}{{k(\varphi-1)}}={fmt(ef)}"))
    m += flow_metrics(wnet, qin, W_dot=p.get("W_net"), m_dot=p.get("m_dot"),
                      eta_heat=float(p["eta_comb"]), LHV=p.get("LHV"),
                      m_fuel=p.get("m_fuel"), fluid_word="air", heat_word="comb")
    paths = [
        {"from": "1", "to": "2", "kind": "compressor", **g.path(s1, s2, "line")},
        {"from": "2", "to": "3", "kind": "heat_in", **g.path(s2, s3, "v" if kind == "otto" else "P")},
        {"from": "3", "to": "4", "kind": "turbine", **g.path(s3, s4, "line")},
        {"from": "4", "to": "1", "kind": "heat_out", **g.path(s4, s1, "v")},
    ]
    return CaseResult(states, m, paths)


def _solve_piston(kind: str, inputs: dict) -> CycleResult:
    p = {**PISTON_DEFAULTS, **{k: v for k, v in inputs.items() if v is not None}}
    _scale_inputs(inputs, p)
    _check_eta(p, "eta_c", "eta_e", "eta_comb")
    if float(p["r"]) <= 1:
        raise InputError("Compression ratio must be above 1.")
    g = _gas(p)
    return CycleResult(kind, {"P": "kPa", "T": "K"},
                       _piston_case(kind, p, g, 1.0, 1.0, False),
                       _piston_case(kind, p, g, float(p["eta_c"]), float(p["eta_e"]), True))


def solve_otto(inputs: dict) -> CycleResult:
    return _solve_piston("otto", inputs)


def solve_diesel(inputs: dict) -> CycleResult:
    inputs = dict(inputs)
    inputs.setdefault("r", 18.0)
    return _solve_piston("diesel", inputs)
