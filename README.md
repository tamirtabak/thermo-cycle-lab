# Thermo Cycle Lab

Interactive thermodynamic cycle simulator for teaching. Build a cycle from component icons, enter the minimum inputs, and get the full state table (P, T, x, v, h, s) for the **ideal and real** cycle, with a hidden LaTeX derivation behind every number.

**v1 cycles:** simple Rankine (water), Brayton, Otto, Diesel (air-standard, selectable gas) and vapour-compression refrigeration (R134a).

## Run it

```bash
# 1. Python solver + API
cd backend
pip install -r requirements.txt
pytest -q                       # regression tests

# 2. Front end
cd ../frontend
npm install
npm run build                   # builds frontend/dist

# 3. Serve both on http://localhost:8000
cd ../backend
uvicorn api:app --port 8000
```

For front-end development, run `uvicorn api:app --reload --port 8000` in `backend/` and `npm run dev` in `frontend/` (Vite proxies `/api`).

**No server?** `frontend/dist` also works as a static site: when `/api` is missing, the app loads the same Python solver into the browser with Pyodide (which ships CoolProp) from the jsDelivr CDN.

## Deploy on Cloudflare

**Workers (connected to Git):** `wrangler.jsonc` at the repo root builds the front end and serves `frontend/dist` as static assets. Leave the root directory empty and the deploy command as `npx wrangler deploy`.

**Pages (alternative):**

Cloudflare dashboard → Workers & Pages → Create → Pages → Connect to Git → `thermo-cycle-lab`, then:

| Setting | Value |
|---|---|
| Production branch | `main` |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Build output directory | `dist` |
| Environment variable | `NODE_VERSION` = `22` |

Every push to `main` redeploys, and every branch or PR gets its own preview URL. Pages has no Python server, so the app runs the solver in the browser (Pyodide + CoolProp, about 15–20 MB on the first load, cached afterwards).

## Using it

- Pick a cycle tab. The standard flow sheet loads with numbered state points on the pipes.
- Click a component to edit its inputs; click empty canvas to see all inputs. Results update as you type.
- Drag parts from the palette, drag them around, and drag a part's ● handle onto another part to connect it. `Delete` removes the selected part or pipe. **Reset** restores the standard cycle.
- Toggle **Real / Ideal**. Isentropic states (2s, 4s) are greyed.
- Click any table value, KPI or result row to see its derivation.
- Rankine: the ▦ button next to each h opens the scanned steam table page with the rows used marked in red, redoes the interpolation and compares it with the app's IAPWS-95 value.
- Out-of-range inputs: values past practical limits get a yellow warning under the field; values past the tables or the physics are refused (`backend/thermo/limits.py`).
- **Optimize cycle** tests each input one realistic step and then pushes them all together inside practical limits (`backend/thermo/optimize.py`). Flow rates only scale the plant, so they never change η.
- **Save / Open** keeps projects in this browser (all five cycles); **Download file** / **Open file** move them as JSON. The last session also restores itself on reload.
- **Export PDF** opens a report preview (flow sheet, inputs, diagrams, stages, state tables, all derivations); use *Print / Save as PDF*.

## Layout

```
backend/thermo/core.py            State, Metric, result containers, fuel/power sizing
backend/thermo/fluids.py          CoolProp wrapper (water, R134a) + constant-cp ideal gas
backend/thermo/cycles/*.py        one solver per cycle; every value records its LaTeX step
backend/thermo/limits.py          input range warnings and hard limits
backend/thermo/optimize.py        sensitivity per input + best settings within limits
backend/api.py                    FastAPI: POST /api/solve and /api/optimize {cycle, inputs}
backend/tests/                    regression tests (course examples, Cengel, table checks)
data/tables/                      course PDF tables extracted to CSV (tools/extract_tables.py)
frontend/src/cycles.js            cycle templates: parts, pipes, state numbers, input fields
frontend/src/Canvas.jsx           drag-and-drop flow sheet
frontend/src/Results.jsx          KPIs, state table, LaTeX steps (KaTeX)
frontend/src/Chart.jsx            T-s, P-h and P-v diagrams, shaded net-work area
frontend/src/tables.js            steam table lookup (which rows, interpolation)
frontend/public/tables/           scanned steam table pages + cell index (tools/index_tables.py)
frontend/src/Report.jsx           printable report; Project.jsx save/open; Optimize.jsx
```

## Property data

- **Water:** CoolProp IAPWS-95. Checked against the course steam tables (`data/tables`): saturation within 0.6 %, superheated within 0.4 %. The check found three misprints in the PDF superheated table (listed in `backend/tests/test_tables_vs_coolprop.py`).
- **R134a:** CoolProp with the ASHRAE reference state, so h and s match the Cengel tables (h = s = 0 for saturated liquid at −40 °C).
- **Gas cycles:** cold-air standard, constant cp and k; s is relative to 298.15 K and 100 kPa.

## Roadmap

v2: reheat and multistage turbines, open and closed feedwater heaters with automatic bleed fractions, regenerators, Brayton-Rankine combined cycle with HRSG, automatic solving of any drawn topology.
