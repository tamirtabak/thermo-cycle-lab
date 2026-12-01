// Runs the Python solver. Uses the FastAPI server when one answers at /api,
// otherwise loads the same Python files into Pyodide (with CoolProp) in the
// browser, so a static deployment works with no server.

const PYODIDE_VERSION = '0.27.7'
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`
const COOLPROP_WHEEL = 'coolprop-6.6.0-cp312-cp312-pyodide_2024_0_wasm32.whl'

let mode = null // 'api' | 'pyodide'
let pyReady = null

async function apiAvailable() {
  try {
    const r = await fetch('api/cycles', { cache: 'no-store' })
    return r.ok && (r.headers.get('content-type') || '').includes('json')
  } catch {
    return false
  }
}

function loadScript(src) {
  return new Promise((res, rej) => {
    const s = document.createElement('script')
    s.src = src
    s.onload = res
    s.onerror = () => rej(new Error('Could not load ' + src))
    document.head.appendChild(s)
  })
}

async function bootPyodide(onStatus) {
  onStatus?.('Loading Python…')
  await loadScript(PYODIDE_URL + 'pyodide.js')
  const py = await window.loadPyodide({ indexURL: PYODIDE_URL })
  onStatus?.('Loading CoolProp…')
  // Load the CoolProp wheel by URL: this skips its declared numpy and
  // matplotlib dependencies (~12 MB) that the solver never imports.
  try {
    await py.loadPackage(PYODIDE_URL + COOLPROP_WHEEL)
    py.runPython('import CoolProp.CoolProp')
  } catch {
    await py.loadPackage(['coolprop'])
  }
  const files = await (await fetch('py/manifest.json')).json()
  for (const f of files) {
    const txt = await (await fetch('py/' + f)).text()
    const dir = f.split('/').slice(0, -1).join('/')
    py.FS.mkdirTree('/home/pyodide/' + dir)
    py.FS.writeFile('/home/pyodide/' + f, txt)
  }
  py.runPython(`
import sys, json
sys.path.insert(0, '/home/pyodide')
from thermo import solve as _solve, InputError as _IE
from thermo.optimize import optimize as _optimize
def _run(cycle, inputs_json, what="solve"):
    fn = _optimize if what == "optimize" else _solve
    try:
        return json.dumps({"ok": True, "data": fn(cycle, json.loads(inputs_json))})
    except (_IE, ValueError) as e:
        return json.dumps({"ok": False, "error": str(e)})
`)
  return py
}

export async function init(onStatus) {
  if (mode) return mode
  if (await apiAvailable()) {
    mode = 'api'
  } else {
    pyReady = bootPyodide(onStatus)
    await pyReady
    mode = 'pyodide'
  }
  onStatus?.('')
  return mode
}

export const solve = (cycle, inputs) => call('solve', cycle, inputs)
export const optimize = (cycle, inputs) => call('optimize', cycle, inputs)

async function call(what, cycle, inputs) {
  if (!mode) await init()
  if (mode === 'api') {
    const r = await fetch('api/' + what, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cycle, inputs }),
    })
    const j = await r.json()
    if (!r.ok) throw new Error(j.detail || 'Solve failed')
    return j
  }
  const py = await pyReady
  const out = JSON.parse(py.globals.get('_run')(cycle, JSON.stringify(inputs), what))
  if (!out.ok) throw new Error(out.error)
  return out.data
}
