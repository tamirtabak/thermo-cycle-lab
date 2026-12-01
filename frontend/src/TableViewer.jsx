import { useEffect, useRef, useState } from 'react'
import { Tex } from './Results.jsx'
import { lookup } from './tables.js'

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [onClose])
  return (
    <div className="modal-bg" onPointerDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal${wide ? ' wide' : ''}`} role="dialog" aria-label={title}>
        <div className="modal-h">
          <h2>{title}</h2>
          <button className="del" onClick={onClose} aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export default function TableViewer({ state, ctx, onClose }) {
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  const first = useRef(null)
  useEffect(() => { lookup(state, ctx).then(setRes).catch((e) => setErr(e.message)) }, [state, ctx])
  const [loaded, setLoaded] = useState(0)
  useEffect(() => {
    const el = first.current
    if (!res || !el) return
    const box = el.closest('.tv-pages')
    const page = el.closest('.tv-page')
    box.scrollTop = page.offsetTop + el.offsetTop - box.clientHeight / 2
    box.scrollLeft = Math.max(0, page.offsetLeft + el.offsetLeft - box.clientWidth / 2)
  }, [res, loaded])

  const diff = res && res.value != null && res.app != null ? ((res.value - res.app) / res.app) * 100 : null
  let firstSet = false
  return (
    <Modal title={`State ${state.id} · steam table`} onClose={onClose} wide>
      {err && <div className="err">{err}</div>}
      {!res && !err && <p className="hint">Loading table…</p>}
      {res?.missing && <p>{res.what}</p>}
      {res && !res.missing && (
        <div className="tv">
          <div className="tv-side">
            <p className="tv-t">{res.title}</p>
            <p>{res.what}</p>
            <p className="hint">{res.interpolated ? 'Between printed rows: linear interpolation of the marked cells.' : 'Printed value, read directly.'}</p>
            {res.eqs.map((e, i) => <Tex key={i} src={e.tex} />)}
            {res.note && <p className="hint">{res.note}</p>}
            {diff != null && (
              <table className="mt tv-cmp">
                <tbody>
                  <tr><td>Table</td><td className="num">{res.value.toFixed(2)}</td><td className="u">kJ/kg</td></tr>
                  <tr><td>App (IAPWS-95)</td><td className="num">{res.app.toFixed(2)}</td><td className="u">kJ/kg</td></tr>
                  <tr><td>Difference</td><td className="num">{diff.toFixed(3)} %</td><td /></tr>
                </tbody>
              </table>
            )}
          </div>
          <div className="tv-pages">
            {res.pages.map((p) => {
              const meta = res.meta[p]
              return (
                <div key={p} className="tv-page">
                  <img src={'tables/' + meta.img} alt={`Steam table, page ${p}`} onLoad={() => setLoaded((n) => n + 1)} />
                  {res.marks.filter((m) => m.page === p).map((m, i) => {
                    const [x0, y0, x1, y1] = m.box
                    const set = !firstSet && !m.soft
                    if (set) firstSet = true
                    return (
                      <span
                        key={i}
                        ref={set ? first : undefined}
                        className={`tv-mark${m.soft ? ' soft' : ''}`}
                        style={{ left: `calc(${(x0 / meta.w) * 100}% - 3px)`, top: `calc(${(y0 / meta.h) * 100}% - 2px)`, width: `calc(${((x1 - x0) / meta.w) * 100}% + 6px)`, height: `calc(${((y1 - y0) / meta.h) * 100}% + 4px)` }}
                        title={m.tag}
                      />
                    )
                  })}
                </div>
              )
            })}
          </div>
        </div>
      )}
    </Modal>
  )
}
