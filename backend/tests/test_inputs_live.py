"""Every input field in the UI must change at least one result.

Mirrors the UI's inputs for each cycle (cycles.js): base values, the scale
choice (net power / fluid flow / fuel flow) and each field nudged by 10 %.
"""
import pytest

from thermo import solve

BASE = {
    "rankine": dict(P_high=10000, T_high=550, P_low=10, eta_pump=0.8, eta_turbine=0.85,
                    eta_boiler=0.9, fuel="lng"),
    "brayton": dict(P1=100, T1=300, rp=10, T3=1400, eta_c=0.85, eta_t=0.88, eta_comb=0.98,
                    gas="air", fuel="lng"),
    "otto": dict(P1=100, T1=300, r=8, q_in=1800, eta_c=0.9, eta_e=0.9, eta_comb=0.95,
                 gas="air", fuel="gasoline"),
    "diesel": dict(P1=100, T1=300, r=18, rc=2, eta_c=0.9, eta_e=0.9, eta_comb=0.95,
                   gas="air", fuel="diesel"),
    "refrigeration": dict(P_cond=800, P_evap=140, eta_c=0.8, superheat=2, subcool=2),
}
SCALES = {
    "rankine": [("W_net", 100000), ("m_dot", 80), ("m_fuel", 6)],
    "brayton": [("W_net", 50000), ("m_dot", 100), ("m_fuel", 3)],
    "otto": [("W_net", 100), ("m_dot", 0.2), ("m_fuel", 0.005)],
    "diesel": [("W_net", 100), ("m_dot", 0.2), ("m_fuel", 0.005)],
    "refrigeration": [("Q_L", 10), ("m_dot", 0.05)],
}
ALT = {"fuel": "hydrogen", "gas": "helium"}
ALL_SCALE = {"W_net", "m_dot", "m_fuel", "Q_L"}


def flat(r):
    c = r["real"]
    out = {}
    for m in c["metrics"] + c["plant"]:
        if m["value"] is not None:
            out["m:" + m["key"]] = round(m["value"], 9)
    for s in c["states"]:
        for k in ("P", "T", "h", "s"):
            if s[k] is not None:
                out[f"s:{s['id']}:{k}"] = round(s[k], 9)
    return out


def run(cycle, inputs, scale):
    full = {**inputs, **{k: None for k in ALL_SCALE}, scale[0]: scale[1]}
    return flat(solve(cycle, full))


CASES = []
for cyc, base in BASE.items():
    for sc in SCALES[cyc]:
        for key in base:
            CASES.append((cyc, sc, key))
        CASES.append((cyc, sc, sc[0]))


@pytest.mark.parametrize("cycle,scale,key", CASES)
def test_field_changes_results(cycle, scale, key):
    base = BASE[cycle]
    ref = run(cycle, base, scale)
    if key == scale[0]:
        changed = run(cycle, base, (key, scale[1] * 1.1))
    elif key in ALT:
        changed = run(cycle, {**base, key: ALT[key]}, scale)
    else:
        v = base[key]
        nv = v * 0.9 if key.startswith("eta") else (v + 3 if key in ("superheat", "subcool") else v * 1.1)
        changed = run(cycle, {**base, key: nv}, scale)
    diff = [k for k in ref if ref[k] != changed.get(k)]
    assert diff, f"{cycle}: changing {key} (scale {scale[0]}) changed nothing"


def test_mass_flow_given_reaches_plant():
    r = solve("rankine", {**BASE["rankine"], "W_net": None, "m_dot": 50})
    plant = {p["key"]: p["value"] for p in r["real"]["plant"]}
    assert plant["m_dot"] == 50
    assert plant["W_dot"] == pytest.approx(50 * next(m["value"] for m in r["real"]["metrics"] if m["key"] == "w_net"))
    assert all(s["power"] is not None for s in r["real"]["stages"])


def test_range_warnings_and_errors():
    from thermo import InputError
    r = solve("rankine", {**BASE["rankine"], "P_low": 1.0, "W_net": 1000})
    assert "P_low" in r["field_warnings"]
    with pytest.raises(InputError):
        solve("rankine", {**BASE["rankine"], "P_high": 1_000_000, "W_net": 1000})
    with pytest.raises(InputError):
        solve("rankine", {**BASE["rankine"], "P_low": 0.1, "W_net": 1000})
