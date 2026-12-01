import { useEffect, useState } from 'react'
import { Modal } from './TableViewer.jsx'
import * as engine from './engine.js'

const pct = (v, isCop) => (isCop ? v.toFixed(3) : (v * 100).toFixed(2) + ' %')
const gainText = (g, isCop) => (isCop ? (g >= 0 ? '+' : '') + g.toFixed(3) : (g >= 0 ? '+' : '') + (g * 100).toFixed(2) + ' pts')
const val = (x, unit) => {
  if (unit === 'kPa' && x >= 1000) return (x / 1000).toFixed(x % 1000 ? 2 : 0) + ' MPa'
  if (!unit) return (+x.toFixed(3)).toString()
  return (+x.toFixed(1)).toString() + ' ' + unit
}

export default function Optimize({ cycle, inputs, onApply, onClose }) {
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => { engine.optimize(cycle, inputs).then(setRes).catch((e) => setErr(e.message)) }, [cycle, inputs])
  const isCop = res?.objective.key === 'cop'
  return (
    <Modal title="Optimize cycle" onClose={onClose} wide>
      {err && <div className="err">{err}</div>}
      {!res && !err && <p className="hint">Testing each input…</p>}
      {res && (
        <div className="opt">
          <div className="opt-head">
            <div><span className="hint">{res.objective.label} now</span><b>{pct(res.objective.value, isCop)}</b></div>
            <div className="arrow">→</div>
            <div><span className="hint">best within practical limits</span><b className="good">{pct(res.best.value, isCop)}</b></div>
            <div><span className="hint">gain</span><b className="good">{gainText(res.best.gain, isCop)}</b></div>
          </div>

          <h3 className="ph">What each input does <small>one realistic step, everything else unchanged</small></h3>
          <table className="mt opt-t">
            <thead><tr><th>Input</th><th>Now</th><th>Try</th><th>{isCop ? 'Δ COP' : 'Δ η'}</th><th /></tr></thead>
            <tbody>
              {res.levers.map((l) => (
                <tr key={l.key}>
                  <td>{l.label}<div className="hint">{l.note}</div></td>
                  <td className="num">{val(l.from, l.unit)}</td>
                  <td className="num">{l.to !== l.from ? val(l.to, l.unit) : '–'}</td>
                  <td className={`num${l.gain > 0 ? ' good' : ''}`}>{l.gain > 0 ? gainText(l.gain, isCop) : <span className="hint">{l.status}</span>}</td>
                  <td>{l.to !== l.from && <button className="btn" onClick={() => onApply({ [l.key]: l.to })}>Apply</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {res.best.changes.length > 0 && (
            <>
              <h3 className="ph">Best settings <small>all inputs pushed together</small></h3>
              <ul className="opt-best">
                {res.best.changes.map((c) => <li key={c.key}>{c.label}: {val(c.from, c.unit)} → <b>{val(c.to, c.unit)}</b></li>)}
              </ul>
              <div className="btns"><button className="btn pri" onClick={() => { onApply(res.best.apply); onClose() }}>Apply best settings</button></div>
            </>
          )}
          {res.notes.map((n) => <p key={n} className="hint">{n}</p>)}
        </div>
      )}
    </Modal>
  )
}
