"""CoolProp vs the course tables scanned from the PDFs (data/tables).

Keeps the solver honest against the numbers students look up by hand.
"""
import csv
from pathlib import Path

import pytest

from thermo.fluids import R134A, WATER

DATA = Path(__file__).resolve().parents[2] / "data" / "tables"


def rows(name):
    with open(DATA / name) as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


def rel(a, b, floor=1.0):
    return abs(a - b) / max(abs(b), floor)


@pytest.mark.parametrize("fluid,table", [(WATER, "steam_sat_T.csv"), (R134A, "r134a_sat_T.csv")])
def test_saturation_tables(fluid, table):
    worst = {}
    for r in rows(table):
        if r["T"] >= fluid.Tcrit - 2 or r["T"] <= 0.02 and fluid is WATER:
            continue
        P = fluid.Psat(r["T"])
        sat = fluid.sat(P)
        for k, ref, tol_floor in (("P", r["P"], 1), ("hf", r["hf"], 50), ("hg", r["hg"], 50),
                                  ("sf", r["sf"], 0.2), ("sg", r["sg"], 0.2)):
            got = P if k == "P" else sat[k]
            e = rel(got, ref, tol_floor)
            worst[k] = max(worst.get(k, (0, None)), (e, r["T"]))
    for k, (e, T) in worst.items():
        assert e < 6e-3, f"{table} {k}: {e:.2%} off at T={T}"


# Rows of the PDF superheated table that disagree with IAPWS-95 because of a
# misprint in the PDF itself (checked against neighbouring rows):
KNOWN_TYPOS = {
    (500.0, 1300.0),   # s printed 6.7749, should be ~9.78
    (1800.0, 1200.0),  # v and h printed 0.776 / 5860.5, should be ~0.378 / 5147
    (3000.0, 300.0),   # s printed 0.6539, should be ~6.54
}


def test_superheated_steam_table():
    bad = []
    for r in rows("steam_superheated.csv"):
        P, T = r["P"], r["T"]
        if P >= WATER.Pcrit * 0.9 and T < 450:
            continue  # near-critical region: old tables differ most
        if P >= 30000 and T >= 1200:
            continue  # beyond IAPWS-IF97 region 2 limits; old tables differ ~0.5%
        try:
            Tsat = WATER.Tsat(P) if P < WATER.Pcrit else -1
        except ValueError:
            Tsat = -1
        st = WATER.state("x", P=P, x=1.0) if abs(T - Tsat) < 0.05 else WATER.state("x", P=P, T=T)
        if rel(st.h, r["h"]) > 4e-3 or rel(st.s, r["s"], 1) > 4e-3:
            bad.append((P, T, r["h"], round(st.h, 1), r["s"], round(st.s, 4)))
    assert {(b[0], b[1]) for b in bad} == KNOWN_TYPOS, bad
