import { useRef, useState } from 'react'
import { ICONS } from './Icons.jsx'
import { COMPONENTS } from './cycles.js'

const W = 800
const H = 500
const NW = 104
const NH = 84

function toSvg(svg, e) {
  const pt = svg.createSVGPoint()
  pt.x = e.clientX
  pt.y = e.clientY
  return pt.matrixTransform(svg.getScreenCTM().inverse())
}

// Elbow route from node a to node b. Of the two L-shaped options, take the one
// whose corner lies farther from the middle of the drawing, so a loop of parts
// is drawn as a clean ring instead of pipes crossing the centre.
function route(a, b, mid) {
  const dx = b.x - a.x
  const dy = b.y - a.y
  if (Math.abs(dy) < NH / 3) {
    const sx = a.x + Math.sign(dx || 1) * (NW / 2)
    const ex = b.x - Math.sign(dx || 1) * (NW / 2)
    return { d: `M${sx} ${a.y} H${ex}`, cx: (sx + ex) / 2, cy: a.y }
  }
  if (Math.abs(dx) < NW / 3) {
    const sy = a.y + Math.sign(dy || 1) * (NH / 2)
    const ey = b.y - Math.sign(dy || 1) * (NH / 2)
    return { d: `M${a.x} ${sy} V${ey}`, cx: a.x, cy: (sy + ey) / 2 }
  }
  const d1 = Math.hypot(b.x - mid.x, a.y - mid.y) // corner (b.x, a.y): horizontal first
  const d2 = Math.hypot(a.x - mid.x, b.y - mid.y) // corner (a.x, b.y): vertical first
  if (d1 >= d2) {
    const sx = a.x + Math.sign(dx) * (NW / 2)
    const ey = b.y - Math.sign(dy) * (NH / 2)
    return { d: `M${sx} ${a.y} H${b.x} V${ey}`, cx: b.x, cy: a.y }
  }
  const sy = a.y + Math.sign(dy) * (NH / 2)
  const ex = b.x - Math.sign(dx) * (NW / 2)
  return { d: `M${a.x} ${sy} V${b.y} H${ex}`, cx: a.x, cy: b.y }
}

// Arrows + values for the energy crossing a component boundary.
// en: { kind, text, sub, fuel?, loss? }; top: node sits in the upper half
function EnergyTag({ en, top }) {
  const cls = { heat_in: 'q-in', heat_out: 'q-out', work_out: 'w-out', work_in: 'w-in' }[en.kind]
  const out = []
  if (en.kind === 'heat_in' || en.kind === 'heat_out') {
    const inward = en.kind === 'heat_in'
    const [y0, y1] = top ? [-36, -6] : [NH + 34, NH + 4]
    const d = inward ? `M${NW / 2} ${y0} V${y1}` : `M${NW / 2} ${y1} V${y0}`
    const ty = top ? -24 : NH + 20
    out.push(
      <g key="q" className={cls}>
        <path d={d} markerEnd={`url(#arr-${cls})`} />
        <text x={NW / 2 + 8} y={ty}>{en.text}</text>
        {en.sub && <text className="sub" x={NW / 2 + 8} y={ty + 13}>{en.sub}</text>}
      </g>,
    )
  } else if (en.kind === 'work_out' || en.kind === 'work_in') {
    const d = en.kind === 'work_out' ? `M${NW - 14} ${NH + 4} V${NH + 32}` : `M${NW - 14} ${NH + 32} V${NH + 6}`
    out.push(
      <g key="w" className={cls}>
        <path d={d} markerEnd={`url(#arr-${cls})`} />
        <text x={NW - 6} y={NH + 20}>{en.text}</text>
        {en.sub && <text className="sub" x={NW - 6} y={NH + 33}>{en.sub}</text>}
      </g>,
    )
  }
  if (en.fuel)
    out.push(
      <g key="f" className="fuel">
        <path d={`M-52 16 H-3`} markerEnd="url(#arr-fuel)" />
        <text x={-8} y={9} textAnchor="end">{en.fuel}</text>
        {en.fuelSub && <text className="sub" x={-8} y={31} textAnchor="end">{en.fuelSub}</text>}
      </g>,
    )
  if (en.loss)
    out.push(
      <g key="l" className="loss">
        <path d={`M${NW + 2} 72 H${NW + 40}`} markerEnd="url(#arr-loss)" />
        <text x={NW + 6} y={88}>{en.loss}</text>
      </g>,
    )
  return <>{out}</>
}

export default function Canvas({ nodes, edges, setNodes, setEdges, selected, setSelected, badges, energy, etaText, onDropType, stateText = {}, readOnly }) {
  const svgRef = useRef(null)
  const [drag, setDrag] = useState(null) // {id, ox, oy} | {link: fromId, x, y}

  const mid = nodes.length ? { x: nodes.reduce((s, n) => s + n.x, 0) / nodes.length, y: nodes.reduce((s, n) => s + n.y, 0) / nodes.length } : { x: W / 2, y: H / 2 }
  const nodeAt = (p) => nodes.find((n) => Math.abs(n.x - p.x) < NW / 2 && Math.abs(n.y - p.y) < NH / 2)

  const onPointerMove = (e) => {
    if (!drag) return
    const p = toSvg(svgRef.current, e)
    if (drag.link) setDrag({ ...drag, x: p.x, y: p.y })
    else
      setNodes((ns) => ns.map((n) => (n.id === drag.id
        ? { ...n, x: Math.max(NW / 2, Math.min(W - NW / 2, p.x - drag.ox)), y: Math.max(NH / 2, Math.min(H - NH / 2, p.y - drag.oy)) }
        : n)))
  }
  const onPointerUp = (e) => {
    if (drag?.link) {
      const target = nodeAt(toSvg(svgRef.current, e))
      if (target && target.id !== drag.link)
        setEdges((es) => [...es.filter((x) => x.from !== drag.link && x.to !== target.id), { from: drag.link, to: target.id }])
    }
    setDrag(null)
  }

  return (
    <svg
      ref={svgRef}
      className="flow"
      viewBox={`0 0 ${W} ${H}`}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerLeave={() => setDrag(null)}
      onPointerDown={(e) => { if (e.target === svgRef.current) setSelected('plant') }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault()
        const t = e.dataTransfer.getData('text/component')
        if (t) { const p = toSvg(svgRef.current, e); onDropType(t, p.x, p.y) }
      }}
    >
      <defs>
        <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r="1" fill="var(--line)" />
        </pattern>
        <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="var(--pipe)" />
        </marker>
        {[['q-in', 'var(--hot)'], ['q-out', 'var(--cold)'], ['w-out', 'var(--work)'], ['w-in', 'var(--ink)'], ['fuel', 'var(--fuel)'], ['loss', 'var(--mute)']].map(([k, c]) => (
          <marker key={k} id={`arr-${k}`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M0 0 L10 5 L0 10 z" fill={c} />
          </marker>
        ))}
      </defs>
      <rect width={W} height={H} fill="url(#grid)" />

      {edges.map((e) => {
        const a = nodes.find((n) => n.id === e.from)
        const b = nodes.find((n) => n.id === e.to)
        if (!a || !b) return null
        const r = route(a, b, mid)
        const badge = badges[`${e.from}>${e.to}`]
        return (
          <g key={`${e.from}>${e.to}`}>
            <path d={r.d} className="pipe" markerEnd="url(#arr)" />
            <path d={r.d} className="pipe-hit" onPointerDown={(ev) => { ev.stopPropagation(); setSelected(`edge:${e.from}>${e.to}`) }} />
            {badge && (
              <g transform={`translate(${r.cx},${r.cy})`} className="badge">
                <circle r="14" />
                <text y="5" textAnchor="middle">{badge}</text>
              </g>
            )}
            {badge && stateText[badge] && (() => {
              const sx = Math.sign(r.cx - mid.x) || 1
              const sy = Math.sign(r.cy - mid.y) || 1
              const lines = stateText[badge]
              const y0 = r.cy + sy * 22 + (sy < 0 ? -(lines.length - 1) * 13 : 8)
              return (
                <text className="st-lab" x={r.cx + sx * 4} y={y0} textAnchor={sx > 0 ? 'start' : 'end'}>
                  {lines.map((l, i) => <tspan key={i} x={r.cx + sx * 4} dy={i ? 13 : 0} className={l.cls}>{l.t}</tspan>)}
                </text>
              )
            })()}
          </g>
        )
      })}

      {nodes.map((n) => {
        const en = energy[n.id]
        const eta = etaText[n.id]
        return (
          <g
            key={n.id}
            transform={`translate(${n.x - NW / 2},${n.y - NH / 2})`}
            className={`node${selected === n.id ? ' sel' : ''}${COMPONENTS[n.type]?.later ? ' later' : ''}`}
            onPointerDown={(e) => {
              e.stopPropagation()
              const p = toSvg(svgRef.current, e)
              setSelected(n.id)
              setDrag({ id: n.id, ox: p.x - n.x, oy: p.y - n.y })
            }}
          >
            <rect width={NW} height={NH} rx="10" className="node-box" />
            <g transform="translate(18,6) scale(1.13)" className="node-icon">{ICONS[n.type]}</g>
            <text x={NW / 2} y={NH - 8} textAnchor="middle" className="node-label">{n.label || COMPONENTS[n.type].name}</text>
            {eta && <text x={2} y={-7} className="node-eta">{eta}</text>}
            {en && <EnergyTag en={en} top={n.y < H / 2} />}
            <circle
              cx={NW - 1} cy={12} r="7" className="port"
              onPointerDown={(e) => {
                e.stopPropagation()
                const p = toSvg(svgRef.current, e)
                setDrag({ link: n.id, x: p.x, y: p.y })
              }}
            />
          </g>
        )
      })}

      {drag?.link && (() => {
        const a = nodes.find((n) => n.id === drag.link)
        return <path d={`M${a.x + NW / 2} ${a.y - NH / 2 + 12} L${drag.x} ${drag.y}`} className="pipe temp" />
      })()}
    </svg>
  )
}
