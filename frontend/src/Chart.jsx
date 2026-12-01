import { useEffect, useRef, useState } from 'react'

const KIND_COLOR = { heat_in: 'var(--hot)', heat_out: 'var(--cold)', turbine: 'var(--work)', pump: 'var(--ink)', compressor: 'var(--ink)', valve: 'var(--mute)' }

function niceTicks(lo, hi, n = 5) {
  const span = hi - lo || 1
  const step0 = span / n
  const mag = 10 ** Math.floor(Math.log10(step0))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || step0
  const out = []
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10))
  return out
}

export default function Chart({ result, kind, showIdeal }) {
  const box = useRef(null)
  const [size, setSize] = useState({ w: 500, h: 320 })
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(box.current)
    return () => ro.disconnect()
  }, [])
  if (!result) return <div className="fig" ref={box} />

  const xk = kind === 'Ts' ? 's' : 'h'
  const yk = kind === 'Ts' ? 'T' : 'P'
  const logY = kind === 'Ph'
  const real = result.real
  const ideal = result.ideal
  const series = [...real.paths, ...(showIdeal ? ideal.paths : [])]
  const pts = series.flatMap((p) => p[xk].map((x, i) => [x, p[yk][i]]))
  const states = real.states
  let xs = pts.map((p) => p[0]).concat(states.map((s) => s[xk]))
  let ys = pts.map((p) => p[1]).concat(states.map((s) => s[yk]))
  const dome = result.dome
  let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys)
  if (dome) {
    // show the whole dome around the cycle
    x0 = Math.min(x0, Math.min(...dome[xk]))
    x1 = Math.max(x1, Math.max(...dome[xk]))
    if (!logY) y0 = Math.min(y0, Math.min(...dome.T))
    if (!logY) y1 = Math.max(y1, Math.max(...dome.T) * 1.02)
    else { y0 = Math.min(y0, ...states.map((s) => s.P)) / 1.6; y1 = Math.max(y1, Math.max(...dome.P)) * 1.3 }
  }
  const padX = (x1 - x0) * 0.06 || 1
  x0 -= padX; x1 += padX
  if (!logY) { const py = (y1 - y0) * 0.06 || 1; y0 -= dome ? 0 : py; y1 += py }

  const { w: W, h: H } = size
  const m = { l: 56, r: 16, t: 14, b: 40 }
  const X = (v) => m.l + ((v - x0) / (x1 - x0)) * (W - m.l - m.r)
  const Y = logY
    ? (v) => H - m.b - ((Math.log10(v) - Math.log10(y0)) / (Math.log10(y1) - Math.log10(y0))) * (H - m.t - m.b)
    : (v) => H - m.b - ((v - y0) / (y1 - y0)) * (H - m.t - m.b)
  const line = (xa, ya) => 'M' + xa.map((x, i) => `${X(x).toFixed(1)} ${Y(ya[i]).toFixed(1)}`).join(' L')

  const xt = niceTicks(x0, x1, W < 420 ? 4 : 7)
  const yt = logY
    ? [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 1e4, 2e4, 5e4, 1e5].filter((v) => v >= y0 && v <= y1)
    : niceTicks(y0, y1, 6)
  const tUnit = result.units.T
  const xl = kind === 'Ts' ? 's, kJ/kg·K' : 'h, kJ/kg'
  const yl = kind === 'Ts' ? `T, ${tUnit}` : 'P, kPa (log)'

  return (
    <div className="fig" ref={box}>
      <svg width={W} height={H}>
        {yt.map((v) => (
          <g key={'y' + v}>
            <line x1={m.l} x2={W - m.r} y1={Y(v)} y2={Y(v)} className="grid" />
            <text x={m.l - 6} y={Y(v) + 4} textAnchor="end" className="tick">{v >= 1e4 ? v / 1000 + 'k' : v}</text>
          </g>
        ))}
        {xt.map((v) => (
          <text key={'x' + v} x={X(v)} y={H - m.b + 18} textAnchor="middle" className="tick">{v}</text>
        ))}
        <text x={W - m.r} y={H - 4} textAnchor="end" className="axis">{xl}</text>
        <text x={m.l + 4} y={m.t + 10} className="axis">{yl}</text>
        {dome && <path d={line(dome[xk], dome[yk])} className="dome" />}
        {showIdeal && ideal.paths.map((p, i) => (
          <path key={'i' + i} d={line(p[xk], p[yk])} className="path ideal" />
        ))}
        {real.paths.map((p, i) => (
          <path key={'r' + i} d={line(p[xk], p[yk])} className="path" stroke={KIND_COLOR[p.kind] || 'var(--ink)'} />
        ))}
        {states.map((s) => (
          <g key={s.id} className={s.id.endsWith('s') ? 'pt iso' : 'pt'}>
            <circle cx={X(s[xk])} cy={Y(s[yk])} r={s.id.endsWith('s') ? 3 : 4.5} />
            <text x={X(s[xk]) + 7} y={Y(s[yk]) - 6}>{s.id}</text>
          </g>
        ))}
      </svg>
    </div>
  )
}
