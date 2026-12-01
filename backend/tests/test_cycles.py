"""Regression tests against Tamir's worked examples and textbook examples."""
import pytest

from thermo import InputError, solve


def by_id(case, sid):
    return next(s for s in case["states"] if s["id"] == sid)


def metric(case, key):
    return next(m["value"] for m in case["metrics"] if m["key"] == key)


def close(a, b, rel=2e-3, abs_=1e-3):
    return a == pytest.approx(b, rel=rel, abs=abs_)


# --- Tamir's Brayton table: k = 1.667, eta_c = eta_t = 0.8 ------------------
def test_brayton_tamir_example():
    r = solve("brayton", {"P1": 1400, "T1": 350, "P2": 6085.0629, "T3": 1000,
                          "eta_c": 0.8, "eta_t": 0.8, "gas": "custom",
                          "cp": 5.1926, "k": 1.667})["real"]
    expected = {"1": (1400, 350), "2s": (6085.0629, 630.0854),
                "2": (6085.0629, 700.10635), "3": (6085.0629, 1000),
                "4s": (1400, 555.48025), "4": (1400, 644.3842)}
    for sid, (P, T) in expected.items():
        st = by_id(r, sid)
        assert close(st["P"], P, rel=1e-6)
        assert close(st["T"], T, rel=1e-5), sid


# --- Tamir's Rankine table, states 7 -> 8 (800 kPa, 500 °C to 10 kPa) -------
def test_rankine_tamir_lp_turbine():
    r = solve("rankine", {"P_high": 800, "T_high": 500, "P_low": 10})["ideal"]
    s1, s3, s4 = by_id(r, "1"), by_id(r, "3"), by_id(r, "4")
    assert close(s1["h"], 191.83)
    assert close(s1["s"], 0.6493)
    assert close(s1["v"], 0.001010)
    assert close(s1["T"], 45.81)
    assert close(s3["h"], 3480.6)
    assert close(s3["s"], 7.8673)
    assert close(s4["x"], 0.96228)
    assert close(s4["h"], 2494.384)


def test_rankine_tamir_pump_and_hp_turbine_inlet():
    r = solve("rankine", {"P_high": 10000, "T_high": 550, "P_low": 10})["ideal"]
    assert close(by_id(r, "2")["h"], 201.92)        # h1 + v1 dP
    # Tamir's table: 3499.55 / 6.74975; IAPWS-95 gives 3501.96 / 6.7585
    assert close(by_id(r, "3")["h"], 3499.55, rel=1e-3)
    assert close(by_id(r, "3")["s"], 6.74975, rel=2e-3)


def test_rankine_real_is_worse_than_ideal():
    r = solve("rankine", {"eta_pump": 0.8, "eta_turbine": 0.85})
    assert metric(r["real"], "eta_th") < metric(r["ideal"], "eta_th")
    s4 = by_id(r["real"], "4")
    s4s = by_id(r["real"], "4s")
    assert s4["h"] > s4s["h"]


def test_rankine_fuel_from_power():
    r = solve("rankine", {"W_net": 100000, "LHV": 42000, "eta_boiler": 0.9})["real"]
    m = metric(r, "m_dot")
    qin = metric(r, "q_in")
    assert close(metric(r, "m_fuel"), m * qin / (0.9 * 42000))


# --- Cengel example 11-1: ideal R134a cycle 0.14 / 0.8 MPa -----------------
def test_refrigeration_cengel_11_1():
    r = solve("refrigeration", {"P_evap": 140, "P_cond": 800, "eta_c": 1})["ideal"]
    assert close(by_id(r, "1")["h"], 239.16, rel=5e-4)
    assert close(by_id(r, "2")["h"], 275.39, rel=5e-4)
    assert close(by_id(r, "3")["h"], 95.47, rel=5e-4)
    assert close(metric(r, "cop"), 3.97, rel=3e-3)


# --- closed-form checks for Otto and Diesel --------------------------------
def test_otto_matches_formula():
    r = solve("otto", {"r": 8, "T1": 290, "P1": 95, "q_in": 750})["ideal"]
    assert close(metric(r, "eta_th"), 1 - 8 ** -0.4, rel=1e-9)


def test_diesel_matches_formula():
    r = solve("diesel", {"r": 18, "rc": 2, "T1": 300})["ideal"]
    k = 1.4
    eta = 1 - 18 ** (1 - k) * (2 ** k - 1) / (k * (2 - 1))
    assert close(metric(r, "eta_th"), eta, rel=1e-9)


def test_every_value_has_steps():
    for cyc in ("rankine", "brayton", "otto", "diesel", "refrigeration"):
        r = solve(cyc, {})
        for case in ("ideal", "real"):
            for st in r[case]["states"]:
                for prop in ("P", "T", "h", "s"):
                    assert prop in st["steps"], (cyc, case, st["id"], prop)


@pytest.mark.parametrize("cyc,bad", [
    ("rankine", {"P_high": 5, "P_low": 10}),
    ("rankine", {"T_high": 100}),
    ("brayton", {"rp": 0.5}),
    ("refrigeration", {"P_evap": 900, "P_cond": 800}),
])
def test_bad_inputs(cyc, bad):
    with pytest.raises(InputError):
        solve(cyc, bad)


# --- stages, plant panel, fuels, Carnot ------------------------------------
@pytest.mark.parametrize("cyc", ["rankine", "brayton", "otto", "diesel"])
def test_stage_energy_balance_and_carnot(cyc):
    r = solve(cyc, {"W_net": 1000})
    for case in ("ideal", "real"):
        c = r[case]
        sign = {"work_out": 1, "work_in": -1, "heat_in": 0, "heat_out": 0}
        w = sum(sign[s["kind"]] * s["value"] for s in c["stages"])
        if cyc == "diesel":
            w += metric(c, "w_23")
        q = sum((1 if s["kind"] == "heat_in" else -1) * s["value"] for s in c["stages"] if s["kind"].startswith("heat"))
        assert close(w, q, rel=1e-6)
        plant = {p["key"]: p["value"] for p in c["plant"]}
        assert plant["eta_th"] < plant["eta_carnot"] < 1


def test_fuel_choice_sets_lhv_and_compares():
    r = solve("rankine", {"fuel": "hydrogen", "W_net": 100000, "eta_boiler": 0.9})
    plant = {p["key"]: p["value"] for p in r["real"]["plant"]}
    Q = plant["Q_dot_in"]
    assert close(plant["m_fuel"], Q / (0.9 * 120000))
    fuels = {f["key"]: f for f in r["fuels"]}
    assert fuels["hydrogen"]["CO2_t_h"] == 0
    assert fuels["coal"]["t_h"] > fuels["lng"]["t_h"]


def test_refrigeration_carnot_cop():
    r = solve("refrigeration", {"P_evap": 140, "P_cond": 800})
    plant = {p["key"]: p["value"] for p in r["real"]["plant"]}
    assert plant["cop"] < plant["cop_carnot"]
