import { useEffect, useMemo, useRef, useState } from 'react'
import Canvas from './Canvas.jsx'
import Chart, { CHARTS, CHART_LABEL } from './Chart.jsx'
import { Icon } from './Icons.jsx'
import { Kpis, MoreMetrics, StateTable } from './Results.jsx'
import { Fuels, Performance, Stages, fmtPower } from './Panels.jsx'
import { COMPONENTS, CYCLES, matchTopology, templateGraph, toSolverInputs } from './cycles.js'
import * as engine from './engine.js'
import TableViewer from './TableViewer.jsx'
import Optimize from './Optimize.jsx'
import Report from './Report.jsx'
import { OpenDialog, SaveDialog, autosave, loadAutosave } from './Project.jsx'

const PALETTE = ['pump', 'boiler', 'turbine', 'condenser', 'compressor', 'combustor', 'cooler', 'piston', 'spark', 'valve', 'evaporator', 'heatx', 'regen', 'fwh', 'solar']

const fresh = () =>
  Object.fromEntries(Object.keys(CYCLES).map((k) => [k, { ...templateGraph(k), inputs: { ...CYCLES[k].defaults } }]))

// start from the last session in this browser, filling any cycle it lacks
const initial = () => {
  const base = fresh()
  const a = loadAutosave()
  if (!a?.all) return { all: base, cycle: 'rankine', name: '' }
  for (const k of Object.keys(base)) if (a.all[k]?.nodes) base[k] = { ...a.all[k], inputs: { ...CYCLES[k].defaults, ...a.all[k].inputs } }
  return { all: base, cycle: CYCLES[a.cycle] ? a.cycle : 'rankine', name: a.name || '' }
}

const fmtP = (P) => (P >= 1000 ? `${+(P / 1000).toFixed(P >= 1e4 ? 1 : 2)} MPa` : `${+P.toFixed(P >= 100 ? 0 : P >= 10 ? 1 : 2)} kPa`)
const fmtNum = (v) => (Math.abs(v) >= 1000 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2))

// "q_{in}" -> <tspan>q<sub>in</sub></tspan>; dot=true gives Q̇ / Ẇ
function Sym({ sym, dot }) {
  const m = /^(\w)_\{?([^}]*)\}?$/.exec(sym || '')
  if (!m) return <tspan>{sym}</tspan>
  const base = dot ? (m[1] === 'w' ? '\u1E86' : m[1].toUpperCase() + '\u0307') : m[1]
  return <tspan>{base}<tspan baselineShift="sub" fontSize="75%">{m[2]}</tspan></tspan>
}

function Field({ f, inputs, set, warn }) {
  if (f.showIf && !f.showIf(inputs)) return null
  const w = warn?.[f.choice ? (inputs[f.key] || f.choice[0].key) : f.key]
  const tip = w ? <span className="fld-warn">{w}</span> : null
  if (f.options)
    return (
      <label className="fld">
        <span>{f.label}</span>
        <select className="wide" value={inputs[f.key]} onChange={(e) => set(f.key, e.target.value)}>
          {f.options.map((o) => (typeof o === 'string' ? <option key={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>))}
        </select>
      </label>
    )
  if (f.choice) {
    const cur = f.choice.find((o) => o.key === inputs[f.key]) || f.choice[0]
    return (
      <label className="fld">
        <select value={cur.key} onChange={(e) => set(f.key, e.target.value)} aria-label={f.label}>
          {f.choice.map((o) => <option key={o.key} value={o.key}>{o.label}</option>)}
        </select>
        <input inputMode="decimal" className={w ? 'warn' : ''} value={inputs[cur.key] ?? ''} onChange={(e) => set(cur.key, e.target.value)} />
        <i>{cur.unit}</i>
        {tip}
      </label>
    )
  }
  return (
    <label className="fld" title={f.hint || ''}>
      <span>{f.label}</span>
      <input inputMode="decimal" className={w ? 'warn' : ''} value={inputs[f.key] ?? ''} placeholder={f.hint ? 'sat.' : ''} onChange={(e) => set(f.key, e.target.value)} />
      <i>{f.unit}</i>
      {tip}
    </label>
  )
}

export default function App() {
  const [boot] = useState(initial)
  const [cycle, setCycle] = useState(boot.cycle)
  const [all, setAll] = useState(boot.all)
  const [projectName, setProjectName] = useState(boot.name)
  const [dialog, setDialog] = useState(null) // 'save' | 'open' | 'opt' | 'report' | {table: state}
  const [labels, setLabels] = useState(true)
  const [selected, setSelected] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('Starting solver…')
  const [ready, setReady] = useState(false)
  const [view, setView] = useState('real')
  const [chart, setChart] = useState(CHARTS[boot.cycle][0])
  const [busy, setBusy] = useState(false)
  const seq = useRef(0)

  const c = CYCLES[cycle]
  const { nodes, edges, inputs } = all[cycle]
  const patch = (p) => setAll((a) => ({ ...a, [cycle]: { ...a[cycle], ...(typeof p === 'function' ? p(a[cycle]) : p) } }))
  const setNodes = (fn) => patch((s) => ({ nodes: typeof fn === 'function' ? fn(s.nodes) : fn }))
  const setEdges = (fn) => patch((s) => ({ edges: typeof fn === 'function' ? fn(s.edges) : fn }))
  const setInput = (k, v) => patch((s) => ({ inputs: { ...s.inputs, [k]: v } }))

  const topo = useMemo(() => matchTopology(cycle, nodes, edges), [cycle, nodes, edges])

  useEffect(() => {
    engine.init(setStatus).then(() => { setReady(true); setStatus('') }).catch((e) => setStatus('Solver failed to load: ' + e.message))
  }, [])

  useEffect(() => {
    if (!ready || !topo.ok) return
    const my = ++seq.current
    setBusy(true)
    const t = setTimeout(() => {
      engine.solve(cycle, toSolverInputs(cycle, inputs))
        .then((r) => { if (my === seq.current) { setResult(r); setError('') } })
        .catch((e) => { if (my === seq.current) setError(e.message) })
        .finally(() => { if (my === seq.current) setBusy(false) })
    }, 250)
    return () => clearTimeout(t)
  }, [ready, cycle, inputs, topo.ok])

  useEffect(() => { setResult(null); setError(''); setSelected(null); setChart(CHARTS[cycle][0]) }, [cycle])
  useEffect(() => { autosave({ all, cycle, name: projectName }) }, [all, cycle, projectName])

  // which role does a node play (from the matched loop, else its template role)
  const roleOf = (id) => {
    if (topo.ok) return Object.entries(topo.roleToNode).find(([, n]) => n === id)?.[0]
    const n = nodes.find((x) => x.id === id)
    return n?.role && c.nodes.some((t) => t.role === n.role) ? n.role : c.nodes.find((t) => t.type === n?.type)?.role
  }

  const badges = {}
  const energy = {}
  const etaText = {}
  const caseNow = result ? result[view] : null
  const plantV = (k) => caseNow?.plant?.find((p) => p.key === k)?.value ?? null
  if (topo.ok) {
    c.loop.forEach((role, i) => {
      const from = topo.roleToNode[role]
      const to = topo.roleToNode[c.loop[(i + 1) % c.loop.length]]
      badges[`${from}>${to}`] = c.states[i]
      const st = caseNow?.stages?.find((s) => s.role === role)
      if (st && st.kind !== 'throttle') {
        const perKg = <><Sym sym={st.sym} /> = {fmtNum(st.value)} kJ/kg</>
        const tag = st.power != null
          ? { kind: st.kind, text: <><Sym sym={st.sym} dot /> {fmtPower(st.power)}</>, sub: perKg }
          : { kind: st.kind, text: perKg }
        if (st.kind === 'heat_in' && plantV('m_fuel') != null && cycle !== 'refrigeration') {
          const mf = plantV('m_fuel')
          tag.fuel = <>ṁ<tspan baselineShift="sub" fontSize="75%">fuel</tspan> {mf >= 0.1 ? mf.toFixed(2) + ' kg/s' : (mf * 3600).toFixed(2) + ' kg/h'}</>
          tag.fuelSub = c.fields.plant.find((f) => f.key === 'fuel')?.options.find((o) => o.value === inputs.fuel)?.label
          const eh = +(cycle === 'rankine' ? inputs.eta_boiler : inputs.eta_comb)
          if (st.power != null && eh > 0 && eh < 1) tag.loss = `loss ${fmtPower(st.power / eh - st.power)} (η ${eh})`
        }
        energy[from] = tag
      } else if (!caseNow && c.heat[role]) {
        energy[from] = { kind: c.heat[role] === 'in' ? 'heat_in' : 'heat_out', text: c.heat[role] === 'in' ? 'Q̇ in' : 'Q̇ out' }
      }
    })
  }
  const stateText = {}
  if (topo.ok && caseNow && labels) {
    const mdot = plantV('m_dot')
    for (const sid of c.states) {
      const s = caseNow.states.find((x) => x.id === sid)
      if (!s) continue
      const lines = [{ t: `P ${fmtP(s.P)}` }, { t: `T ${fmtNum(s.T)} ${result.units.T}` }]
      if (s.x != null && s.x > 0 && s.x < 1) lines.push({ t: `x ${s.x.toFixed(3)}` })
      if (sid === '1' && mdot != null) lines.push({ t: `ṁ ${mdot >= 0.1 ? mdot.toFixed(2) + ' kg/s' : (mdot * 3600).toFixed(1) + ' kg/h'}`, cls: 'mdot' })
      stateText[sid] = lines
    }
  }
  for (const n of nodes) {
    const role = roleOf(n.id)
    const f = (c.fields[role] || []).find((x) => x.key.startsWith('eta'))
    if (f && inputs[f.key] !== '' && inputs[f.key] != null) etaText[n.id] = `η ${view === 'ideal' && !f.key.match(/boiler|comb/) ? 1 : inputs[f.key]}`
  }

  const addNode = (type, x = 400, y = 230) => {
    const id = `${type}-${Date.now().toString(36)}`
    setNodes((ns) => [...ns, { id, type, x, y }])
    setSelected(id)
  }
  const removeNode = (id) => {
    patch((s) => ({ nodes: s.nodes.filter((n) => n.id !== id), edges: s.edges.filter((e) => e.from !== id && e.to !== id) }))
    setSelected(null)
  }

  useEffect(() => {
    const onKey = (e) => {
      if ((e.key === 'Delete' || e.key === 'Backspace') && selected && !['INPUT', 'SELECT'].includes(document.activeElement?.tagName)) {
        if (selected.startsWith('edge:')) {
          const [f, t] = selected.slice(5).split('>')
          setEdges((es) => es.filter((x) => !(x.from === f && x.to === t)))
          setSelected(null)
        } else if (nodes.some((n) => n.id === selected)) removeNode(selected)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const selNode = nodes.find((n) => n.id === selected)
  const selRole = selNode ? roleOf(selNode.id) : null
  const compFields = selRole ? c.fields[selRole] || [] : []
  const caseData = result ? result[view] : null
  const fieldWarn = result?.field_warnings || {}
  const applyInputs = (vals) => {
    const extra = {}
    if (cycle === 'refrigeration') {
      if ('P_evap' in vals) extra.evapset = 'P_evap'
      if ('P_cond' in vals) extra.condset = 'P_cond'
    }
    if ((cycle === 'diesel' || cycle === 'otto') && 'T3' in vals) extra.heatin = 'T3'
    if (cycle === 'diesel' && 'rc' in vals) extra.heatin = 'rc'
    patch((st) => ({ inputs: { ...st.inputs, ...vals, ...extra } }))
  }
  const openProject = (p) => {
    const base = fresh()
    for (const k of Object.keys(base)) if (p.all[k]?.nodes) base[k] = { ...p.all[k], inputs: { ...CYCLES[k].defaults, ...p.all[k].inputs } }
    setAll(base); setCycle(CYCLES[p.cycle] ? p.cycle : 'rankine'); setProjectName(p.name || '')
  }
  const newProject = () => { setAll(fresh()); setProjectName(''); setSelected(null) }
  const flowSvg = () => {
    const el = document.querySelector('.canvas svg.flow')
    if (!el) return ''
    const clone = el.cloneNode(true)
    clone.querySelectorAll('.port, .pipe-hit').forEach((x) => x.remove())
    return clone.outerHTML
  }
  const [reportSvg, setReportSvg] = useState('')
  const reset = () => { setAll((a) => ({ ...a, [cycle]: { ...templateGraph(cycle), inputs: { ...c.defaults } } })); setSelected(null) }

  return (
    <div className="app">
      <header className="bar">
        <h1>Cycle Lab</h1>
        <nav className="tabs">
          {Object.entries(CYCLES).map(([k, v]) => (
            <button key={k} className={`tab${k === cycle ? ' on' : ''}`} onClick={() => setCycle(k)}>{v.name}</button>
          ))}
        </nav>
        <div className="proj-bar">
          {projectName && <span className="pname" title="Current project">{projectName}</span>}
          <button className="btn" onClick={newProject} title="Start over with the standard cycles">New</button>
          <button className="btn" onClick={() => setDialog('open')}>Open</button>
          <button className="btn" onClick={() => setDialog('save')}>Save</button>
          <button className="btn" disabled={!result} onClick={() => { setReportSvg(flowSvg()); setDialog('report') }}>Export PDF</button>
        </div>
      </header>

      <section className="work">
        <div className="pal">
          {PALETTE.map((t) => (
            <div
              key={t}
              className={`ic${COMPONENTS[t].later ? ' later' : ''}`}
              draggable
              onDragStart={(e) => e.dataTransfer.setData('text/component', t)}
              onDoubleClick={() => addNode(t)}
              title={COMPONENTS[t].later ? 'Coming in v2' : 'Drag onto the canvas'}
            >
              <Icon type={t} size={26} />
              <span>{COMPONENTS[t].name}</span>
            </div>
          ))}
        </div>

        <div className="canvas">
          <Canvas
            nodes={nodes} edges={edges} setNodes={setNodes} setEdges={setEdges}
            selected={selected} setSelected={setSelected} badges={badges} energy={energy} etaText={etaText}
            onDropType={(t, x, y) => addNode(t, x, y)} stateText={stateText}
          />
          <div className="canvas-msg">
            <span className={topo.ok ? '' : 'warn'}>{topo.ok ? (status || (busy ? 'Solving…' : 'Drag parts · drag ● to connect · Del removes')) : topo.message}</span>
            <span className="fluid-tag">{c.fluid}</span>
          </div>
          <div className="canvas-tools">
            <label className="chk"><input type="checkbox" checked={labels} onChange={(e) => setLabels(e.target.checked)} /> State values</label>
            <button className="reset" onClick={reset} title="Back to the standard cycle">Reset</button>
          </div>
        </div>

        <aside className="insp">
          {selNode && (
            <div className="grp">
              <div className="grp-h">
                <h2>{selNode.label || COMPONENTS[selNode.type].name}</h2>
                <button className="del" onClick={() => removeNode(selNode.id)} title="Remove">✕</button>
              </div>
              {compFields.length ? compFields.map((f) => <Field key={f.key} f={f} inputs={inputs} set={setInput} warn={fieldWarn} />)
                : <p className="none">{COMPONENTS[selNode.type].later ? 'Coming in v2.' : 'No inputs.'}</p>}
            </div>
          )}
          {!selNode && (
            <div className="grp">
              <h2>Inputs</h2>
              {(() => {
                const seen = new Set()
                return c.loop.map((role) => {
                  const fs = (c.fields[role] || []).filter((f) => !seen.has(f.key) && seen.add(f.key))
                  if (!fs.length) return null
                  const n = c.nodes.find((x) => x.role === role)
                  return (
                    <div key={role} className="sub">
                      <h3>{n.label || COMPONENTS[n.type].name}</h3>
                      {fs.map((f) => <Field key={f.key} f={f} inputs={inputs} set={setInput} warn={fieldWarn} />)}
                    </div>
                  )
                })
              })()}
            </div>
          )}
          <div className="grp">
            <h2>Plant</h2>
            {c.fields.plant.map((f) => <Field key={f.key} f={f} inputs={inputs} set={setInput} warn={fieldWarn} />)}
          </div>
        </aside>
      </section>

      <section className="out">
        {error && <div className="err">{error}</div>}
        {result?.warnings?.map((w) => <div key={w} className="warnline">{w}</div>)}
        {caseData && (
          <div className="res">
            <div className="left">
              <div className="row">
                <div className="seg">
                  <button className={view === 'real' ? 'on' : ''} onClick={() => setView('real')}>Real</button>
                  <button className={view === 'ideal' ? 'on' : ''} onClick={() => setView('ideal')}>Ideal</button>
                </div>
                <span className="hint">Click any value for its derivation</span>
                <button className="btn opt-btn" onClick={() => setDialog('opt')}>Optimize cycle</button>
              </div>
              <Kpis case={caseData} keys={c.kpis} />
              <Stages stages={caseData.stages} />
              <h3 className="ph">State table</h3>
              <StateTable case={caseData} tUnit={result.units.T} onTable={cycle === 'rankine' ? (st) => setDialog({ table: st }) : null} />
              {cycle === 'rankine' && <p className="hint">▦ next to h opens the steam table at the rows used.</p>}
              <MoreMetrics case={caseData} skip={c.kpis} />
            </div>
            <div className="right">
              <div className="chart">
                <div className="seg">
                  {CHARTS[cycle].map((k) => <button key={k} className={chart === k ? 'on' : ''} onClick={() => setChart(k)}>{CHART_LABEL[k]}</button>)}
                </div>
                <Chart result={result} kind={chart} showIdeal />
                <div className="legend"><i className="l-real" />real <i className="l-ideal" />ideal <i className="l-hot" />heat in <i className="l-cold" />heat out <b className="l-area" />area ≈ net work{caseData.metrics.find((x) => x.key === 'w_net') ? ` (${caseData.metrics.find((x) => x.key === 'w_net').value.toFixed(1)} kJ/kg)` : ''}</div>
              </div>
              <div className="panel">
                <h2>Plant</h2>
                <Performance plant={caseData.plant} stages={caseData.stages} cycle={cycle} />
                {view === 'real' && <Fuels fuels={result.fuels} current={inputs.fuel} />}
              </div>
            </div>
          </div>
        )}
        {!ready && !error && (
          <div className="loading">
            <span className="spin" aria-hidden="true" />
            <div>
              <b>{status || 'Starting solver…'}</b>
              <p className="hint">The Python solver (with CoolProp) runs in your browser. The first visit downloads it, about 15 s. After that it loads from cache.</p>
            </div>
          </div>
        )}
        {ready && !caseData && !error && <div className="empty">{topo.ok ? 'Solving…' : topo.message}</div>}
      </section>

      {dialog === 'save' && <SaveDialog snapshot={{ all, cycle }} defaultName={projectName || `${c.name} ${new Date().toLocaleDateString()}`} onSaved={setProjectName} onClose={() => setDialog(null)} />}
      {dialog === 'open' && <OpenDialog onOpen={openProject} onClose={() => setDialog(null)} />}
      {dialog === 'opt' && <Optimize cycle={cycle} inputs={toSolverInputs(cycle, inputs)} onApply={applyInputs} onClose={() => setDialog(null)} />}
      {dialog?.table && <TableViewer state={dialog.table} ctx={{ P_low: +inputs.P_low, P_high: +inputs.P_high }} onClose={() => setDialog(null)} />}
      {dialog === 'report' && result && <Report cycle={cycle} result={result} inputs={inputs} projectName={projectName} flowSvg={reportSvg} onClose={() => setDialog(null)} />}
    </div>
  )
}
