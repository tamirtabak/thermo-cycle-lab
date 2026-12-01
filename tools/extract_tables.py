"""Extract the course property tables from the PDFs into CSV.

Usage:
  python tools/extract_tables.py STEAM_PDF R134A_PDF OUT_DIR

Needs `pdftotext` (poppler). Writes:
  steam_sat_T.csv       Table A.1.1  saturated water by temperature
  steam_sat_P.csv       Table A1.2   saturated water by pressure
  steam_superheated.csv Table A.1.3  superheated steam
  r134a_sat_T.csv       Table A-11   saturated R134a by temperature
Units: T °C, P kPa, v m3/kg, u h kJ/kg, s kJ/kg.K
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

NUM = re.compile(r"-?\d+(?:\.\d+)?")
SAT_COLS = ["T", "P", "vf", "vg", "uf", "ufg", "ug", "hf", "hfg", "hg", "sf", "sfg", "sg"]


def pdf_text(path: str) -> list[str]:
    out = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def section(lines: list[str], start: str, stop: str) -> list[str]:
    out, on = [], False
    for ln in lines:
        if ln.lstrip().startswith(start):
            on = True
        elif on and ln.lstrip().startswith(stop):
            break
        if on:
            out.append(ln)
    return out


def nums(line: str) -> list[float]:
    return [float(x) for x in NUM.findall(re.sub(r"(?<=\s)[a-zA-Z](?=\d)", "", line))]


def steam_sat_T(lines):
    rows, mpa = [], False
    for ln in section(lines, "Table A.1.1", "Table A1.2"):
        if "MPa" in ln:
            mpa = True
        v = nums(ln)
        if len(v) == 13 and "Table" not in ln:
            if mpa:
                v[1] *= 1000
            rows.append(v)
    return rows


def steam_sat_P(lines):
    rows, mpa = [], False
    for ln in section(lines, "Table A1.2", "Table A.1.3"):
        if "MPa" in ln:
            mpa = True
        v = nums(ln)
        if len(v) == 13 and "Table" not in ln:
            P, T = v[0], v[1]
            rows.append([T, P * 1000 if mpa else P] + v[2:])
    return rows


def steam_superheated(lines):
    rows = []
    heads: list[tuple[int, float]] = []  # (column position, P kPa)
    for ln in section(lines, "Table A.1.3", "Table A.1.4"):
        if "p =" in ln:
            heads = []
            for m in re.finditer(r"p\s*=\s*([\d.]+)\s*MPa", ln):
                heads.append((m.start(), float(m.group(1)) * 1000))
            continue
        if not heads or not re.match(r"^\s*(Sat\.?\s*)?\d", ln):
            continue
        toks = [(m.start(), float(m.group())) for m in NUM.finditer(ln)]
        groups = [toks[i:i + 5] for i in range(0, len(toks) - len(toks) % 5, 5)]
        for g in groups:
            pos = g[0][0]
            # the block whose header starts nearest to the left of this group
            P = min(heads, key=lambda h: abs(h[0] - pos + 8))[1]
            T, v, u, h, s = (x[1] for x in g)
            rows.append([P, T, v, u, h, s])
    return rows


def r134a_sat_T(lines):
    rows = []
    for ln in section(lines, "TABLE A–11", "TABLE A–12"):
        v = nums(ln)
        if len(v) == 13 and 0.0005 < v[2] < 0.002:
            rows.append(v)
    # the PDF text drops minus signs: the table runs -40 ... 0 ... +100
    zero = next(i for i, r in enumerate(rows) if r[0] == 0)
    for r in rows[:zero]:
        r[0] = -r[0]
    rows.sort(key=lambda r: r[0])
    return rows


def write(path: Path, cols, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    print(f"{path.name}: {len(rows)} rows")


def main(steam_pdf, r134a_pdf, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = pdf_text(steam_pdf)
    write(out / "steam_sat_T.csv", SAT_COLS, steam_sat_T(st))
    write(out / "steam_sat_P.csv", SAT_COLS, steam_sat_P(st))
    write(out / "steam_superheated.csv", ["P", "T", "v", "u", "h", "s"], steam_superheated(st))
    write(out / "r134a_sat_T.csv", SAT_COLS, r134a_sat_T(pdf_text(r134a_pdf)))


if __name__ == "__main__":
    main(*sys.argv[1:4])
