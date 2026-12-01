"""Index the scanned steam tables so the app can point at a cell.

Usage:
  python tools/index_tables.py STEAM_PDF OUT_DIR

Writes OUT_DIR/steam-p{N}.png (pages 2-7 of the course PDF) and
OUT_DIR/steam-index.json with, for every table row, its values and the box
(x0, y0, x1, y1 in PDF points, origin top-left) of every cell:
  satT : Table A.1.1 saturated water by temperature   (page 2)
  satP : Table A1.2  saturated water by pressure      (page 3)
  sup  : Table A.1.3 superheated steam                 (pages 4-7)
Units: T °C, P kPa (the PDF's MPa columns are converted).
Needs poppler (pdftotext, pdftoppm).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

NUM = re.compile(r"^-?\d+(?:\.\d+)?$")
SAT = ["T", "P", "vf", "vg", "uf", "ufg", "ug", "hf", "hfg", "hg", "sf", "sfg", "sg"]
SUP = ["T", "v", "u", "h", "s"]
DPI = 150


def words(pdf: str, first: int, last: int) -> list[dict]:
    out = subprocess.run(["pdftotext", "-f", str(first), "-l", str(last), "-bbox", pdf, "-"],
                         capture_output=True, text=True, check=True).stdout
    pages = []
    for i, pg in enumerate(out.split("<page ")[1:]):
        w, h = map(float, re.search(r'width="([\d.]+)" height="([\d.]+)"', pg).groups())
        ws = [dict(x0=float(a), y0=float(b), x1=float(c), y1=float(d), t=t)
              for a, b, c, d, t in re.findall(
                  r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', pg)]
        pages.append({"page": first + i, "w": w, "h": h, "words": ws})
    return pages


def rows_of(ws: list[dict], gap: float = 4.0) -> list[list[dict]]:
    ws = sorted(ws, key=lambda w: (w["y0"] + w["y1"]) / 2)
    rows, cur, last = [], [], None
    for w in ws:
        yc = (w["y0"] + w["y1"]) / 2
        if last is not None and yc - last > gap:
            rows.append(sorted(cur, key=lambda w: w["x0"]))
            cur = []
        cur.append(w)
        last = yc
    if cur:
        rows.append(sorted(cur, key=lambda w: w["x0"]))
    return rows


def box(w: dict) -> list[float]:
    return [round(w["x0"], 1), round(w["y0"], 1), round(w["x1"], 1), round(w["y1"], 1)]


def assign(nums: list[dict], centers: list[float]) -> dict[int, dict]:
    out = {}
    for w in nums:
        xc = (w["x0"] + w["x1"]) / 2
        i = min(range(len(centers)), key=lambda j: abs(centers[j] - xc))
        out[i] = w
    return out


def sat_table(page: dict, first_col: str) -> list[dict]:
    """first_col 'T' (A.1.1) or 'P' (A1.2). MPa rows follow a 'MPa' word."""
    rows, centers, mpa = [], None, False
    cols = SAT if first_col == "T" else ["P", "T"] + SAT[2:]
    for r in rows_of(page["words"]):
        if any(w["t"] == "MPa" for w in r) and any(NUM.match(w["t"]) for w in r):
            mpa = True
        nums = [w for w in r if NUM.match(w["t"])]
        if len(nums) == 13 and centers is None:
            centers = [(w["x0"] + w["x1"]) / 2 for w in nums]
        if centers is None or len(nums) < 10:
            continue
        cells = assign(nums, centers)
        if len(cells) < 13:
            continue
        vals = {cols[i]: float(cells[i]["t"]) for i in range(13)}
        if mpa:
            vals["P"] *= 1000
        rows.append({"page": page["page"], "vals": vals,
                     "cells": {cols[i]: box(cells[i]) for i in range(13)},
                     "row": [round(min(w["x0"] for w in r), 1), round(min(w["y0"] for w in nums), 1),
                             round(max(w["x1"] for w in r), 1), round(max(w["y1"] for w in nums), 1)]})
    return rows


def sup_table(page: dict) -> list[dict]:
    out = []
    heads: list[float] = []     # P (kPa) of the 3 blocks
    centers: list[float] | None = None
    pending: list[list[dict]] = []
    for r in rows_of(page["words"]):
        if any(w["t"] == "MPa" for w in r):
            heads = [float(w["t"]) * 1000 for w in r if NUM.match(w["t"])]
            centers, pending = None, []
            continue
        if not heads:
            continue
        nums = [w for w in r if NUM.match(w["t"])]
        if not nums:
            continue
        if centers is None:
            if len(nums) == 5 * len(heads):
                centers = [(w["x0"] + w["x1"]) / 2 for w in nums]
                for pr in pending:
                    out.extend(_sup_rows(page, pr, centers, heads))
                pending = []
            else:
                pending.append(nums)
                continue
        out.extend(_sup_rows(page, nums, centers, heads))
    return out


def _sup_rows(page, nums, centers, heads):
    cells = assign(nums, centers)
    res = []
    for b, P in enumerate(heads):
        blk = {SUP[c]: cells.get(b * 5 + c) for c in range(5)}
        if not all(blk.values()):
            continue
        vals = {k: float(w["t"]) for k, w in blk.items()}
        vals["P"] = P
        res.append({"page": page["page"], "vals": vals, "cells": {k: box(w) for k, w in blk.items()}})
    # first row of each block is the saturated state (T = Tsat)
    return res


def main(pdf: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pages = words(pdf, 2, 7)
    by = {p["page"]: p for p in pages}
    satT = sat_table(by[2], "T")
    satP = sat_table(by[3], "P")
    sup = [r for n in (4, 5, 6, 7) for r in sup_table(by[n])]
    seen = set()
    for r in sup:  # mark the first (saturated) row of each pressure block
        r["sat"] = r["vals"]["P"] not in seen
        seen.add(r["vals"]["P"])
    idx = {
        "source": Path(pdf).name, "dpi": DPI,
        "pages": {str(p["page"]): {"w": p["w"], "h": p["h"], "img": f"steam-p{p['page']}.png"} for p in pages},
        "satT": satT, "satP": satP, "sup": sup,
    }
    (out / "steam-index.json").write_text(json.dumps(idx, separators=(",", ":")))
    for n in range(2, 8):
        subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-r", str(DPI), "-gray", "-png",
                        "-singlefile", pdf, str(out / f"steam-p{n}")], check=True)
    print(f"satT {len(satT)} rows, satP {len(satP)} rows, sup {len(sup)} rows, "
          f"{len(seen)} pressures")


if __name__ == "__main__":
    main(*sys.argv[1:3])
