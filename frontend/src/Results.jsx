import katex from 'katex'
import { Fragment, useState } from 'react'

export function Tex({ src, inline }) {
  let s = src || ''
  if (s.includes('\\\\') && !s.includes('\\begin')) s = '\\begin{gathered}' + s + '\\end{gathered}'
  const html = katex.renderToString(s, { displayMode: !inline, throwOnError: false, strict: false })
  return inline
    ? <span className="tex-i" dangerouslySetInnerHTML={{ __html: html }} />
    : <div className="tex" dangerouslySetInnerHTML={{ __html: html }} />
}

const COLS = [
  { k: 'P', head: 'P', unit: 'kPa', nd: 2 },
  { k: 'T', head: 'T', unit: null, nd: 2 },
  { k: 'x', head: 'x', unit: '', nd: 4 },
  { k: 'v', head: 'v', unit: 'm³/kg', nd: 6 },
  { k: 'h', head: 'h', unit: 'kJ/kg', nd: 2 },
  { k: 's', head: 's', unit: 'kJ/kg·K', nd: 4 },
]

const fmtVal = (v, nd) => {
  if (v === null || v === undefined) return '–'
  if (Math.abs(v) >= 1e5) return v.toExponential(3)
  if (nd === 6 && Math.abs(v) >= 0.1) return v.toFixed(4)
  return v.toFixed(nd)
}

export function Kpis({ case: c, keys }) {
  const [open, setOpen] = useState(null)
  const ms = keys.map((k) => c.metrics.find((m) => m.key === k)).filter(Boolean)
  const show = (m) => {
    if (m.unit === '' && ['eta_th', 'bwr', 'eta_overall'].includes(m.key)) return (m.value * 100).toFixed(2) + ' %'
    const v = m.value
    return Math.abs(v) >= 1000 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(3)
  }
  const openM = ms.find((m) => m.key === open)
  return (
    <>
      <div className="kpis">
        {ms.map((m) => (
          <button key={m.key} className={`k k-${m.key}${open === m.key ? ' on' : ''}`} onClick={() => setOpen(open === m.key ? null : m.key)}>
            <b>{show(m)}</b>
            <span>{m.label}{m.unit && !['eta_th', 'bwr'].includes(m.key) ? `, ${m.unit}` : ''}</span>
          </button>
        ))}
      </div>
      {openM && <div className="steps-box"><Tex src={openM.latex} /></div>}
    </>
  )
}

export function MoreMetrics({ case: c, skip }) {
  const [open, setOpen] = useState(null)
  const ms = c.metrics.filter((m) => !skip.includes(m.key))
  return (
    <details className="more">
      <summary>All results</summary>
      <table className="mt">
        <tbody>
          {ms.map((m) => (
            <Fragment key={m.key}>
              <tr className="r" onClick={() => setOpen(open === m.key ? null : m.key)}>
                <td>{m.label}</td>
                <td>{m.value === null ? '' : fmtVal(m.value, 4)}</td>
                <td className="u">{m.unit}</td>
                <td className="f">ƒ</td>
              </tr>
              {open === m.key && <tr><td colSpan="4" className="steps-cell"><Tex src={m.latex} /></td></tr>}
            </Fragment>
          ))}
        </tbody>
      </table>
    </details>
  )
}

export function StateTable({ case: c, tUnit, highlight, onTable, expandAll }) {
  const [open, setOpen] = useState(null) // {id, prop|null}
  const toggle = (id, prop) =>
    setOpen(open && open.id === id && open.prop === prop ? null : { id, prop })
  return (
    <div className="scroll">
      <table className="st">
        <thead>
          <tr>
            <th>State</th>
            {COLS.map((col) => (
              <th key={col.k}>{col.head}<small>{col.k === 'T' ? tUnit : col.unit}</small></th>
            ))}
            <th />
          </tr>
        </thead>
        <tbody>
          {c.states.map((s) => (
            <Fragment key={s.id}>
              <tr className={`r${s.id.endsWith('s') ? ' iso' : ''}${highlight === s.id ? ' hl' : ''}`}>
                <td className="sid" onClick={() => toggle(s.id, null)} title={s.label}>{s.id}</td>
                {COLS.map((col) => (
                  <td
                    key={col.k}
                    className={`cell${s.steps[col.k] ? ' has' : ''}${open?.id === s.id && open?.prop === col.k ? ' on' : ''}`}
                    onClick={() => s.steps[col.k] && toggle(s.id, col.k)}
                  >
                    {fmtVal(s[col.k], col.nd)}
                    {onTable && col.k === 'h' && (
                      <button className="tbl-btn" title="Show in the steam tables" onClick={(e) => { e.stopPropagation(); onTable(s) }}>
                        <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M1.5 6.5h13M1.5 10h13M6 6.5v7" stroke="currentColor" strokeWidth="1.2" /></svg>
                      </button>
                    )}
                  </td>
                ))}
                <td className="f" onClick={() => toggle(s.id, null)}>{open?.id === s.id ? '▾' : 'ƒ'}</td>
              </tr>
              {(expandAll || open?.id === s.id) && (
                <tr>
                  <td colSpan={COLS.length + 2} className="steps-cell">
                    <div className="steps-head">{s.label}{s.phase ? ` · ${s.phase}` : ''}</div>
                    {(!expandAll && open.prop ? [open.prop] : COLS.map((x) => x.k)).filter((k) => s.steps[k]).map((k) => (
                      <Tex key={k} src={s.steps[k]} />
                    ))}
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  )
}
