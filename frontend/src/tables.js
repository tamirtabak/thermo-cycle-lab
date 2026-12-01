// Points a water/steam state at the rows of the scanned course steam tables
// (public/tables/steam-index.json, built by tools/index_tables.py).
// lookup() says which table, which 1, 2 or 4 cells, and redoes the
// interpolation, so the student can compare the table with the app's value.

let idxPromise = null
export const loadIndex = () => (idxPromise ||= fetch('tables/steam-index.json').then((r) => r.json()))

const TITLES = {
  satP: 'Table A1.2 · Saturated steam (pressure)',
  satT: 'Table A.1.1 · Saturated steam (temperature)',
  sup: 'Table A.1.3 · Superheated steam',
}
const close = (a, b) => Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b))
const f = (x, nd = 4) => (x == null ? '–' : (+x.toFixed(nd)).toString())

// rows bracketing x on column key (sorted ascending), 1 row if exact
function bracket(rows, key, x) {
  const s = [...rows].sort((a, b) => a.vals[key] - b.vals[key])
  const hit = s.find((r) => close(r.vals[key], x))
  if (hit) return [hit]
  for (let i = 0; i < s.length - 1; i++)
    if (s[i].vals[key] < x && x < s[i + 1].vals[key]) return [s[i], s[i + 1]]
  return null
}

const interp = (x, xa, xb, ya, yb) => ya + ((x - xa) / (xb - xa)) * (yb - ya)

// one property from 1 or 2 rows, with the LaTeX for it
function fromRows(rows, key, xkey, x, sym, xsym) {
  if (rows.length === 1) return { value: rows[0].vals[key], tex: `${sym}=${f(rows[0].vals[key], 5)}\\ \\text{(read directly, ${xsym}=${f(x)})}` }
  const [a, b] = rows
  const v = interp(x, a.vals[xkey], b.vals[xkey], a.vals[key], b.vals[key])
  return {
    value: v,
    tex: `${sym}=${sym}_a+\\frac{${xsym}-${xsym}_a}{${xsym}_b-${xsym}_a}(${sym}_b-${sym}_a)\\\\=${f(a.vals[key], 5)}+\\frac{${f(x)}-${f(a.vals[xkey])}}{${f(b.vals[xkey])}-${f(a.vals[xkey])}}(${f(b.vals[key], 5)}-${f(a.vals[key], 5)})\\\\=${f(v, 5)}`,
  }
}

// marks: [{page, box, tag}]
const marks = (rows, cols) => rows.flatMap((r) => cols.map((c) => ({ page: r.page, box: r.cells[c], tag: c })))

function satAtP(idx, P, cols, what) {
  const rows = bracket(idx.satP, 'P', P)
  if (!rows) return null
  const eqs = cols.map((c) => fromRows(rows, c, 'P', P, c.replace(/^(.)(.*)$/, '$1_{$2}'), 'P'))
  return { table: 'satP', title: TITLES.satP, rows, marks: marks(rows, cols), eqs, what, interpolated: rows.length > 1 }
}

function superheated(idx, P, T) {
  const blocks = [...new Set(idx.sup.map((r) => r.vals.P))].sort((a, b) => a - b)
  const exact = blocks.find((p) => close(p, P))
  const pick = exact != null ? [exact] : (() => {
    for (let i = 0; i < blocks.length - 1; i++) if (blocks[i] < P && P < blocks[i + 1]) return [blocks[i], blocks[i + 1]]
    return null
  })()
  if (!pick) return null
  const per = []
  for (const p of pick) {
    const rows = bracket(idx.sup.filter((r) => close(r.vals.P, p)), 'T', T)
    if (!rows) return null
    per.push({ P: p, rows, h: fromRows(rows, 'h', 'T', T, 'h', 'T') })
  }
  const eqs = per.map((b) => ({ ...b.h, tex: `P=${f(b.P / 1000)}\\,MPa:\\quad ` + b.h.tex }))
  let value = per[0].h.value
  if (per.length === 2) {
    value = interp(P, per[0].P, per[1].P, per[0].h.value, per[1].h.value)
    eqs.push({ value, tex: `h=h_{P_a}+\\frac{P-P_a}{P_b-P_a}(h_{P_b}-h_{P_a})\\\\=${f(per[0].h.value, 5)}+\\frac{${f(P)}-${f(per[0].P)}}{${f(per[1].P)}-${f(per[0].P)}}(${f(per[1].h.value, 5)}-${f(per[0].h.value, 5)})\\\\=${f(value, 5)}` })
  }
  const rows = per.flatMap((b) => b.rows)
  return {
    table: 'sup', title: TITLES.sup, rows, eqs, value,
    marks: [...marks(rows, ['h']), ...rows.map((r) => ({ page: r.page, box: r.cells.T, tag: 'T', soft: true }))],
    what: `h at P = ${f(P)} kPa, T = ${f(T, 2)} °C`,
    interpolated: rows.length > 1,
  }
}

// state: one row of the app's state table (Rankine). ctx: {P_low, P_high}
export async function lookup(state, ctx) {
  const idx = await loadIndex()
  const id = state.id
  const twoPhase = state.x != null && state.x > 1e-9 && state.x < 1 - 1e-9
  let out = null
  if (id === '1') {
    out = satAtP(idx, state.P, ['hf', 'vf', 'sf'], `h₁ = h_f at ${f(state.P)} kPa (saturated liquid)`)
    if (out) out.value = out.eqs[0].value
  } else if (id === '2' || id === '2s') {
    out = satAtP(idx, ctx.P_low, ['hf', 'vf'], `h₂ₛ = h₁ + v₁(P₂ − P₁): h_f and v_f at the pump inlet, ${f(ctx.P_low)} kPa`)
    if (out) {
      const [h1, v1] = out.eqs
      const h2s = h1.value + v1.value * (ctx.P_high - ctx.P_low)
      out.eqs.push({ value: h2s, tex: `h_{2s}=h_f+v_f(P_2-P_1)=${f(h1.value, 3)}+${f(v1.value, 6)}(${f(ctx.P_high)}-${f(ctx.P_low)})=${f(h2s, 3)}` })
      out.value = id === '2s' ? h2s : null
      out.note = id === '2' ? 'h₂ then divides the pump work by η pump (see the h₂ derivation).' : null
    }
  } else if (id === '3') {
    if (state.x != null && state.x >= 1 - 1e-9) {
      out = satAtP(idx, state.P, ['hg', 'sg'], `h₃ = h_g at ${f(state.P)} kPa (saturated vapour)`)
      if (out) out.value = out.eqs[0].value
    } else out = superheated(idx, state.P, state.T)
  } else if (id === '4' || id === '4s') {
    if (twoPhase) {
      out = satAtP(idx, state.P, ['hf', 'hfg', 'sf', 'sfg'], `Wet steam at ${f(state.P)} kPa: h = h_f + x·h_fg`)
      if (out) {
        const [hf, hfg] = out.eqs
        const v = hf.value + state.x * hfg.value
        out.eqs.push({ value: v, tex: `h_{${id}}=h_f+x\\,h_{fg}=${f(hf.value, 3)}+${f(state.x)}\\cdot${f(hfg.value, 2)}=${f(v, 3)}\\quad(x\\ \\text{from the app})` })
        out.value = v
      }
    } else out = superheated(idx, state.P, state.T)
  }
  if (!out) return { missing: true, what: 'This state is outside the printed table range.' }
  out.app = state.h
  out.pages = [...new Set(out.marks.map((m) => m.page))]
  out.meta = idx.pages
  return out
}
