import { Fragment, useState } from 'react'
import { Tex } from './Results.jsx'

export const fmtPower = (kw) => {
  if (kw === null || kw === undefined) return ''
  const a = Math.abs(kw)
  if (a >= 1000) return (kw / 1000).toFixed(a >= 1e5 ? 1 : 2) + ' MW'
  return kw.toFixed(a >= 100 ? 0 : a >= 10 ? 1 : 2) + ' kW'
}
const fmtNum = (v) => (Math.abs(v) >= 1000 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(3))

const KIND = {
  work_in: { cls: 'win', sym: 'W in' },
  work_out: { cls: 'wout', sym: 'W out' },
  heat_in: { cls: 'qin', sym: 'Q in' },
  heat_out: { cls: 'qout', sym: 'Q out' },
  throttle: { cls: 'thr', sym: 'h = const' },
}

export function Stages({ stages }) {
  const [open, setOpen] = useState(null)
  const st = stages.find((s) => s.from === open)
  return (
    <div className="stages-wrap">
      <h3 className="ph">Stages</h3>
      <div className="stages">
        {stages.map((s) => (
          <button key={s.from} className={`stage ${KIND[s.kind].cls}${open === s.from ? ' on' : ''}`} onClick={() => setOpen(open === s.from ? null : s.from)}>
            <span className="stage-h">{s.from}→{s.to} {s.name}</span>
            <b>{s.kind === 'throttle' ? 'h₄ = h₃' : `${KIND[s.kind].sym} ${fmtNum(s.value)}`}</b>
            <span className="stage-u">{s.kind === 'throttle' ? 'no work, no heat' : `kJ/kg${s.power != null ? ' · ' + fmtPower(s.power) : ''}`}</span>
          </button>
        ))}
      </div>
      {st && (
        <div className="steps-box">
          <div className="steps-head">{st.from}→{st.to} {st.name} · <Inline src={st.process} /></div>
          {st.eqs.map((e, i) => <Tex key={i} src={e} />)}
        </div>
      )}
    </div>
  )
}

function Inline({ src }) {
  return <Tex src={src} inline />
}

const PCT = new Set(['eta_th', 'eta_overall', 'eta_carnot', 'eta_ratio', 'cop_ratio'])

export function Performance({ plant, stages, cycle }) {
  const [open, setOpen] = useState(null)
  const get = (k) => plant.find((p) => p.key === k)
  const show = (p) => (PCT.has(p.key) ? (p.value * 100).toFixed(2) + ' %' : p.unit === 'kW' ? fmtPower(p.value) : fmtNum(p.value) + (p.unit ? ' ' + p.unit : ''))
  const groups = cycle === 'refrigeration'
    ? [['Performance', ['cop', 'cop_carnot', 'cop_ratio']], ['Flow', ['m_dot', 'W_dot', 'Q_L_dot', 'Q_H_dot']]]
    : [['Efficiency', ['eta_th', 'eta_overall', 'eta_carnot', 'eta_ratio']], ['Flow', ['m_dot', 'W_dot', 'Q_dot_in', 'Q_dot_out', 'm_fuel', 'fuel_h']]]
  return (
    <div className="perf">
      <EnergyBar stages={stages} cycle={cycle} />
      {groups.map(([title, keys]) => {
        const rows = keys.map(get).filter(Boolean)
        if (!rows.length) return null
        return (
          <div key={title}>
            <h3 className="ph">{title}</h3>
            <table className="mt">
              <tbody>
                {rows.map((p) => (
                  <Fragment key={p.key}>
                    <tr className={`r p-${p.key}${open === p.key ? ' on' : ''}`} onClick={() => setOpen(open === p.key ? null : p.key)}>
                      <td>{p.label}</td>
                      <td className="num">{show(p)}</td>
                      <td className="f">{open === p.key ? '▾' : 'ƒ'}</td>
                    </tr>
                    {open === p.key && <tr><td colSpan="3" className="steps-cell"><Tex src={p.latex} /></td></tr>}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )
      })}
    </div>
  )
}

// Q in = W net + Q out (or W in + Q L = Q H for refrigeration), drawn to scale
export function EnergyBar({ stages, cycle }) {
  const sum = (k) => stages.filter((s) => s.kind === k).reduce((a, s) => a + s.value, 0)
  const qin = sum('heat_in'), qout = sum('heat_out'), win = sum('work_in'), wout = sum('work_out')
  const usePower = stages.every((s) => s.power != null)
  const unit = usePower ? stages[0].power / (stages[0].value || 1) : null
  const lab = (v) => (usePower ? fmtPower(v * unit) : fmtNum(v) + ' kJ/kg')
  if (cycle === 'refrigeration') {
    const tot = qout
    return (
      <div className="ebar">
        <div className="ebar-row"><span className="seg-qin" style={{ width: (qin / tot) * 100 + '%' }}>Q L {lab(qin)}</span><span className="seg-win" style={{ width: (win / tot) * 100 + '%' }}>W {lab(win)}</span></div>
        <div className="ebar-row"><span className="seg-qout" style={{ width: '100%' }}>Q H rejected {lab(qout)}</span></div>
      </div>
    )
  }
  const wnet = qin - qout
  return (
    <div className="ebar" title="Energy balance per cycle: heat in = net work + heat out">
      <div className="ebar-row"><span className="seg-qin" style={{ width: '100%' }}>Q in {lab(qin)}</span></div>
      <div className="ebar-row">
        <span className="seg-wnet" style={{ width: (wnet / qin) * 100 + '%' }}>W net {lab(wnet)}</span>
        <span className="seg-qout" style={{ width: (qout / qin) * 100 + '%' }}>Q out {lab(qout)}</span>
      </div>
      <div className="ebar-note">W {stages.find((s) => s.kind === 'work_out')?.name.toLowerCase()} {lab(wout)} − W {stages.find((s) => s.kind === 'work_in')?.name.toLowerCase()} {lab(win)} = W net</div>
    </div>
  )
}

export function Fuels({ fuels, current }) {
  const [open, setOpen] = useState(null)
  if (!fuels?.length) return null
  const kg = Math.max(...fuels.map((f) => f.t_h)) < 1
  const k = kg ? 1000 : 1
  const u = kg ? 'kg/h' : 't/h'
  return (
    <div>
      <h3 className="ph">Fuel comparison <small>same plant, same output</small></h3>
      <div className="scroll">
        <table className="mt fuels">
          <thead><tr><th>Fuel</th><th>LHV MJ/kg</th><th>Fuel {u}</th><th>CO₂ {u}</th><th /></tr></thead>
          <tbody>
            {fuels.map((f) => (
              <Fragment key={f.key}>
                <tr className={`r${f.key === current ? ' cur' : ''}`} onClick={() => setOpen(open === f.key ? null : f.key)}>
                  <td>{f.name}</td>
                  <td className="num">{(f.LHV / 1000).toFixed(1)}</td>
                  <td className="num">{(f.t_h * k).toFixed(2)}</td>
                  <td className="num">{(f.CO2_t_h * k).toFixed(2)}</td>
                  <td className="f">{open === f.key ? '▾' : 'ƒ'}</td>
                </tr>
                {open === f.key && <tr><td colSpan="5" className="steps-cell"><Tex src={f.latex} /></td></tr>}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      <p className="fine">Typical LHV and CO₂ factors; real fuels vary by grade.</p>
    </div>
  )
}
