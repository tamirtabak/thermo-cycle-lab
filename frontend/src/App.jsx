import { useEffect, useMemo, useRef, useState } from 'react'
import Canvas from './Canvas.jsx'
import Chart from './Chart.jsx'
import { Icon } from './Icons.jsx'
import { Kpis, MoreMetrics, StateTable } from './Results.jsx'
import { Fuels, Performance, Stages, fmtPower } from './Panels.jsx'
import { COMPONENTS, CYCLES, matchTopology, templateGraph, toSolverInputs } from './cycles.js'
import * as engine from './engine.js'

const PALETTE = ['pump', 'boiler', 'turbine', 'condenser', 'compressor', 'combustor', 'cooler', 'piston', 'spark', 'valve', 'evaporator', 'heatx', 'regen', 'fwh', 'solar']

const initial = () =>
  Object.fromEntries(Object.keys(CYCLES).map((k) => [k, { ...templateGraph(k), inputs: { ...CYCLES[k].defaults } }]))

function Field({ f, inputs, set }) {
  if (f.showIf && !f.showIf(inputs)) return null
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
        <input inputMode="decimal" value={inputs[cur.key] ?? ''} onChange={(e) => set(cur.key, e.target.value)} />
        <i>{cur.unit}</i>
      </label>
    )
  }
  return (
    <label className="fld" title={f.hint || ''}>
      <span>{f.label}</span>
      <input inputMode="decimal" value={inputs[f.key] ?? ''} placeholder={f.hint ? 'sat.' : ''} onChange={(e) => set(f.key, e.target.value)} />
      <i>{f.unit}</i>
    </label>
  )
}

export default function App() {
  const [cycle, setCycle] = useState('rankine')
  const [all, setAll] = useState(initial)
  const [selected, setSelected] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('Starting solver…')
  const [ready, setReady] = useState(false)
  const [view, setView] = useState('real')
  const [chart, setChart] = useState('Ts')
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

  useEffect(() => { setResult(null); setError(''); setSelected(null) }, [cycle])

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
  if (topo.ok) {
    c.loop.forEach((role, i) => {
      const from = topo.roleToNode[role]
      const to = topo.roleToNode[c.loop[(i + 1) % c.loop.length]]
      badges[`${from}>${to}`] = c.states[i]
      const st = caseNow?.stages?.find((s) => s.role === role)
      if (st && st.kind !== 'throttle') {
        const sym = { heat_in: 'Q̇ in', heat_out: 'Q̇ out', work_out: 'Ẇ out', work_in: 'Ẇ in' }[st.kind]
        energy[from] = { kind: st.kind, text: `${sym} ${st.power != null ? fmtPower(st.power) : st.value.toFixed(1) + ' kJ/kg'}` }
      } else if (!caseNow && c.heat[role]) {
        energy[from] = { kind: c.heat[role] === 'in' ? 'heat_in' : 'heat_out', text: c.heat[role] === 'in' ? 'Q̇ in' : 'Q̇ out' }
      }
    })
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
        <span className="fluid">{c.fluid}</span>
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
            onDropType={(t, x, y) => addNode(t, x, y)}
          />
          <div className={`canvas-msg${topo.ok ? '' : ' warn'}`}>
            {topo.ok ? (status || (busy ? 'Solving…' : 'Drag parts · drag ● to connect · Del removes')) : topo.message}
          </div>
          <button className="reset" onClick={reset} title="Back to the standard cycle">Reset</button>
        </div>

        <aside className="insp">
          {selNode && (
            <div className="grp">
              <div className="grp-h">
                <h2>{selNode.label || COMPONENTS[selNode.type].name}</h2>
                <button className="del" onClick={() => removeNode(selNode.id)} title="Remove">✕</button>
              </div>
              {compFields.length ? compFields.map((f) => <Field key={f.key} f={f} inputs={inputs} set={setInput} />)
                : <p className="none">{COMPONENTS[selNode.type].later ? 'Coming in v2.' : 'No inputs.'}</p>}
            </div>
          )}
          {!selNode && (
            <div className="grp">
              <h2>Inputs</h2>
              {c.loop.map((role) => (c.fields[role] || []).length ? (
                <div key={role} className="sub">
                  <h3>{c.nodes.find((n) => n.role === role).label || COMPONENTS[c.nodes.find((n) => n.role === role).type].name}</h3>
                  {c.fields[role].map((f) => <Field key={f.key} f={f} inputs={inputs} set={setInput} />)}
                </div>
              ) : null)}
            </div>
          )}
          <div className="grp">
            <h2>Plant</h2>
            {c.fields.plant.map((f) => <Field key={f.key} f={f} inputs={inputs} set={setInput} />)}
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
              </div>
              <Kpis case={caseData} keys={c.kpis} />
              <Stages stages={caseData.stages} />
              <h3 className="ph">State table</h3>
              <StateTable case={caseData} tUnit={result.units.T} />
              <MoreMetrics case={caseData} skip={c.kpis} />
            </div>
            <div className="right">
              <div className="chart">
                <div className="seg">
                  <button className={chart === 'Ts' ? 'on' : ''} onClick={() => setChart('Ts')}>T–s</button>
                  <button className={chart === 'Ph' ? 'on' : ''} onClick={() => setChart('Ph')}>P–h</button>
                </div>
                <Chart result={result} kind={chart} showIdeal />
                <div className="legend"><i className="l-real" />real <i className="l-ideal" />ideal <i className="l-hot" />heat in <i className="l-cold" />heat out</div>
              </div>
              <div className="panel">
                <h2>Plant</h2>
                <Performance plant={caseData.plant} stages={caseData.stages} cycle={cycle} />
                {view === 'real' && <Fuels fuels={result.fuels} current={inputs.fuel} />}
              </div>
            </div>
          </div>
        )}
        {!caseData && !error && <div className="empty">{status || (topo.ok ? 'Solving…' : topo.message)}</div>}
      </section>
    </div>
  )
}
