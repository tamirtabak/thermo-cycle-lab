import { Fragment, useEffect } from 'react'
import Chart, { CHARTS, CHART_LABEL } from './Chart.jsx'
import { StateTable, Tex } from './Results.jsx'
import { fmtPower } from './Panels.jsx'
import { CYCLES } from './cycles.js'

const num = (v) => (v == null ? '–' : Math.abs(v) >= 1000 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(2) : v.toFixed(4))
const PCT = new Set(['eta_th', 'eta_overall', 'eta_carnot', 'eta_ratio', 'cop_ratio', 'bwr'])
const show = (m) => (m.value == null ? '' : PCT.has(m.key) ? (m.value * 100).toFixed(2) + ' %' : m.unit === 'kW' ? fmtPower(m.value) : num(m.value) + (m.unit ? ' ' + m.unit : ''))

function inputRows(cycle, inputs) {
  const c = CYCLES[cycle]
  const rows = []
  const seen = new Set()
  for (const [role, fields] of Object.entries(c.fields)) {
    const part = role === 'plant' ? 'Plant' : c.nodes.find((n) => n.role === role)?.label || role[0].toUpperCase() + role.slice(1)
    for (const f of fields) {
      if (f.showIf && !f.showIf(inputs)) continue
      if (f.choice) {
        const o = f.choice.find((x) => x.key === inputs[f.key]) || f.choice[0]
        if (seen.has(o.key)) continue
        seen.add(o.key)
        rows.push([part, o.label, inputs[o.key], o.unit])
      } else if (f.options) {
        const o = f.options.find((x) => (x.value ?? x) === inputs[f.key])
        rows.push([part, f.label, o?.label ?? o ?? inputs[f.key], ''])
      } else {
        if (seen.has(f.key)) continue
        seen.add(f.key)
        rows.push([part, f.label, inputs[f.key] === '' || inputs[f.key] == null ? (f.hint || '–') : inputs[f.key], f.unit === '–' ? '' : f.unit])
      }
    }
  }
  return rows
}

export default function Report({ cycle, result, inputs, projectName, flowSvg, onClose }) {
  const c = CYCLES[cycle]
  const real = result.real
  const ideal = result.ideal
  useEffect(() => {
    document.body.classList.add('printing')
    const t = `${c.name} cycle${projectName ? ' – ' + projectName : ''}`
    const old = document.title
    document.title = t
    return () => { document.body.classList.remove('printing'); document.title = old }
  }, [c.name, projectName])
  const kp = c.kpis.map((k) => real.metrics.find((m) => m.key === k)).filter(Boolean)

  return (
    <div className="report-bg">
      <div className="report-bar no-print">
        <span>Report preview</span>
        <button className="btn pri" onClick={() => window.print()}>Print / Save as PDF</button>
        <button className="btn" onClick={onClose}>Close</button>
      </div>
      <article className="report">
        <header>
          <h1>{c.name} cycle</h1>
          <p className="hint">{projectName ? projectName + ' · ' : ''}{new Date().toLocaleString()} · Working fluid: {c.fluid} · Cycle Lab</p>
        </header>

        <section className="r-two">
          <div>
            <h2>Flow sheet</h2>
            <div className="r-flow" dangerouslySetInnerHTML={{ __html: flowSvg }} />
          </div>
          <div>
            <h2>Inputs</h2>
            <table className="mt">
              <tbody>
                {inputRows(cycle, inputs).map(([part, label, v, u], i) => (
                  <tr key={i}><td className="hint">{part}</td><td>{label}</td><td className="num">{String(v)}</td><td className="u">{u}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {result.warnings?.length > 0 && <section>{result.warnings.map((w) => <p key={w} className="warnline">⚠ {w}</p>)}</section>}

        <section>
          <h2>Key results <small>real cycle</small></h2>
          <div className="r-kpis">
            {kp.map((m) => <div key={m.key}><b>{show(m)}</b><span>{m.label}</span></div>)}
          </div>
        </section>

        <section className="r-charts">
          {CHARTS[cycle].map((k) => (
            <figure key={k}>
              <Chart result={result} kind={k} showIdeal fixed={{ w: 320, h: 240 }} />
              <figcaption>{CHART_LABEL[k]} diagram · solid real, dashed ideal</figcaption>
            </figure>
          ))}
        </section>

        <section>
          <h2>Stages</h2>
          {real.stages.map((s) => (
            <div key={s.from} className="r-stage">
              <h3>{s.from}→{s.to} {s.name} <small><Tex src={s.process} inline /></small></h3>
              {s.eqs.map((e, i) => <Tex key={i} src={e} />)}
            </div>
          ))}
        </section>

        <section className="r-break">
          <h2>State table <small>real cycle</small></h2>
          <StateTable case={real} tUnit={result.units.T} />
          <h2>State table <small>ideal cycle</small></h2>
          <StateTable case={ideal} tUnit={result.units.T} />
        </section>

        <section>
          <h2>Plant and efficiency</h2>
          <table className="mt r-plant">
            <tbody>
              {real.plant.map((p) => (
                <Fragment key={p.key}>
                  <tr><td>{p.label}</td><td className="num">{show(p)}</td></tr>
                  <tr><td colSpan="2" className="steps-cell"><Tex src={p.latex} /></td></tr>
                </Fragment>
              ))}
            </tbody>
          </table>
        </section>

        {result.fuels?.length > 0 && (
          <section>
            <h2>Fuel comparison <small>same plant, same output</small></h2>
            <table className="mt">
              <thead><tr><th>Fuel</th><th>LHV MJ/kg</th><th>Fuel kg/s</th><th>CO₂ t/h</th></tr></thead>
              <tbody>
                {result.fuels.map((f) => (
                  <tr key={f.key} className={f.key === inputs.fuel ? 'cur' : ''}><td>{f.name}</td><td className="num">{(f.LHV / 1000).toFixed(1)}</td><td className="num">{f.m_fuel.toFixed(4)}</td><td className="num">{f.CO2_t_h.toFixed(2)}</td></tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        <section className="r-break">
          <h2>Derivations <small>every state value, real cycle</small></h2>
          <StateTable case={real} tUnit={result.units.T} expandAll />
        </section>
        <p className="hint">Water: IAPWS-95 (CoolProp). R134a: CoolProp, ASHRAE reference. Gas cycles: cold-air standard, constant cp.</p>
      </article>
    </div>
  )
}
