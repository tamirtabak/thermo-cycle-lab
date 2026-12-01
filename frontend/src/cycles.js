// Cycle templates: the components, how they connect, which state number sits
// on each pipe, and which inputs each component owns.
// Coordinates are in the canvas viewBox (800 x 460).

export const COMPONENTS = {
  pump: { name: 'Pump' },
  boiler: { name: 'Boiler' },
  turbine: { name: 'Turbine' },
  condenser: { name: 'Condenser' },
  compressor: { name: 'Compressor' },
  combustor: { name: 'Combustor' },
  cooler: { name: 'Heat sink' },
  piston: { name: 'Piston' },
  spark: { name: 'Heat add' },
  valve: { name: 'Valve' },
  evaporator: { name: 'Evaporator' },
  heatx: { name: 'Heat exch.', later: true },
  regen: { name: 'Regenerator', later: true },
  fwh: { name: 'Feed heater', later: true },
  solar: { name: 'Solar / geo', later: true },
}

const scaleChoice = (fluid) => ({
  key: 'scale', label: 'Size by', choice: [
    { key: 'W_net', label: 'Net power', unit: 'kW' },
    { key: 'm_dot', label: `ṁ ${fluid}`, unit: 'kg/s' },
    { key: 'm_fuel', label: 'ṁ fuel', unit: 'kg/s' },
  ],
})

export const FUEL_OPTIONS = [
  { value: 'lng', label: 'Natural gas / LNG' },
  { value: 'diesel', label: 'Diesel' },
  { value: 'gasoline', label: 'Gasoline' },
  { value: 'fueloil', label: 'Heavy fuel oil' },
  { value: 'coal', label: 'Coal' },
  { value: 'hydrogen', label: 'Hydrogen' },
  { value: 'biomass', label: 'Wood pellets' },
  { value: 'custom', label: 'Custom LHV' },
]

const fuelFields = [
  { key: 'fuel', label: 'Fuel', options: FUEL_OPTIONS },
  { key: 'LHV', label: 'LHV', unit: 'kJ/kg', optional: true, showIf: (i) => i.fuel === 'custom' },
]

const gasFields = [
  { key: 'gas', label: 'Gas', options: ['air', 'helium', 'argon', 'custom'] },
  { key: 'cp', label: 'cp', unit: 'kJ/kg·K', optional: true, showIf: (i) => i.gas === 'custom' },
  { key: 'k', label: 'k', unit: '–', optional: true, showIf: (i) => i.gas === 'custom' },
]

export const CYCLES = {
  rankine: {
    name: 'Rankine',
    fluid: 'Water (IAPWS-95)',
    nodes: [
      { role: 'pump', type: 'pump', x: 150, y: 250 },
      { role: 'boiler', type: 'boiler', x: 400, y: 90 },
      { role: 'turbine', type: 'turbine', x: 650, y: 250 },
      { role: 'condenser', type: 'condenser', x: 400, y: 380 },
    ],
    loop: ['pump', 'boiler', 'turbine', 'condenser'],
    states: ['2', '3', '4', '1'], // state on pipe leaving each loop member
    heat: { boiler: 'in', condenser: 'out' },
    fields: {
      pump: [
        { key: 'P_low', label: 'P in', unit: 'kPa' },
        { key: 'P_high', label: 'P out', unit: 'kPa' },
        { key: 'eta_pump', label: 'η pump', unit: '–' },
      ],
      boiler: [
        { key: 'P_high', label: 'P', unit: 'kPa' },
        { key: 'T_high', label: 'T out', unit: '°C', optional: true, hint: 'blank = sat. vapour' },
        { key: 'eta_boiler', label: 'η boiler', unit: '–' },
      ],
      turbine: [{ key: 'eta_turbine', label: 'η turbine', unit: '–' }],
      condenser: [{ key: 'P_low', label: 'P', unit: 'kPa' }],
      plant: [scaleChoice('steam'), ...fuelFields],
    },
    defaults: { P_high: 10000, T_high: 550, P_low: 10, eta_pump: 0.8, eta_turbine: 0.85, eta_boiler: 0.9, scale: 'W_net', W_net: 100000, fuel: 'lng', LHV: 42000 },
    kpis: ['eta_th', 'eta_overall', 'w_net', 'q_in', 'bwr'],
  },
  brayton: {
    name: 'Brayton',
    fluid: 'Ideal gas, constant cp',
    nodes: [
      { role: 'compressor', type: 'compressor', x: 170, y: 250 },
      { role: 'combustor', type: 'combustor', x: 400, y: 90 },
      { role: 'turbine', type: 'turbine', x: 630, y: 250 },
      { role: 'cooler', type: 'cooler', x: 400, y: 390 },
    ],
    loop: ['compressor', 'combustor', 'turbine', 'cooler'],
    states: ['2', '3', '4', '1'],
    heat: { combustor: 'in', cooler: 'out' },
    fields: {
      compressor: [
        { key: 'P1', label: 'P in', unit: 'kPa' },
        { key: 'T1', label: 'T in', unit: 'K' },
        { key: 'rp', label: 'rp', unit: '–' },
        { key: 'eta_c', label: 'η comp.', unit: '–' },
      ],
      combustor: [
        { key: 'T3', label: 'T out', unit: 'K' },
        { key: 'eta_comb', label: 'η comb.', unit: '–' },
      ],
      turbine: [{ key: 'eta_t', label: 'η turbine', unit: '–' }],
      cooler: [],
      plant: [...gasFields, scaleChoice('air'), ...fuelFields],
    },
    defaults: { P1: 100, T1: 300, rp: 10, T3: 1400, eta_c: 0.85, eta_t: 0.88, eta_comb: 0.98, gas: 'air', scale: 'W_net', W_net: 50000, fuel: 'lng', LHV: 42000 },
    kpis: ['eta_th', 'eta_overall', 'w_net', 'q_in', 'bwr'],
  },
  otto: {
    name: 'Otto',
    fluid: 'Air standard, constant cp',
    nodes: [
      { role: 'compression', type: 'piston', x: 170, y: 250, label: 'Compression' },
      { role: 'heat', type: 'spark', x: 400, y: 90, label: 'Spark (v = c)' },
      { role: 'expansion', type: 'piston', x: 630, y: 250, label: 'Power stroke' },
      { role: 'exhaust', type: 'cooler', x: 400, y: 390, label: 'Exhaust (v = c)' },
    ],
    loop: ['compression', 'heat', 'expansion', 'exhaust'],
    states: ['2', '3', '4', '1'],
    heat: { heat: 'in', exhaust: 'out' },
    fields: {
      compression: [
        { key: 'P1', label: 'P1', unit: 'kPa' },
        { key: 'T1', label: 'T1', unit: 'K' },
        { key: 'r', label: 'r', unit: '–' },
        { key: 'eta_c', label: 'η comp.', unit: '–' },
      ],
      heat: [{ key: 'heatin', label: 'Set', choice: [
        { key: 'q_in', label: 'q in', unit: 'kJ/kg' },
        { key: 'T3', label: 'T max', unit: 'K' },
      ] }],
      expansion: [{ key: 'eta_e', label: 'η exp.', unit: '–' }],
      exhaust: [],
      plant: [...gasFields, { key: 'eta_comb', label: 'η comb.', unit: '–' }, scaleChoice('air'), ...fuelFields],
    },
    defaults: { P1: 100, T1: 300, r: 8, heatin: 'q_in', q_in: 1800, T3: 2500, eta_c: 1, eta_e: 1, eta_comb: 1, gas: 'air', scale: 'W_net', W_net: 100, fuel: 'gasoline', LHV: 44000 },
    kpis: ['eta_th', 'eta_overall', 'w_net', 'q_in', 'mep'],
  },
  diesel: {
    name: 'Diesel',
    fluid: 'Air standard, constant cp',
    nodes: [
      { role: 'compression', type: 'piston', x: 170, y: 250, label: 'Compression' },
      { role: 'heat', type: 'spark', x: 400, y: 90, label: 'Injection (P = c)' },
      { role: 'expansion', type: 'piston', x: 630, y: 250, label: 'Power stroke' },
      { role: 'exhaust', type: 'cooler', x: 400, y: 390, label: 'Exhaust (v = c)' },
    ],
    loop: ['compression', 'heat', 'expansion', 'exhaust'],
    states: ['2', '3', '4', '1'],
    heat: { heat: 'in', exhaust: 'out' },
    fields: {
      compression: [
        { key: 'P1', label: 'P1', unit: 'kPa' },
        { key: 'T1', label: 'T1', unit: 'K' },
        { key: 'r', label: 'r', unit: '–' },
        { key: 'eta_c', label: 'η comp.', unit: '–' },
      ],
      heat: [{ key: 'heatin', label: 'Set', choice: [
        { key: 'rc', label: 'φ cut-off', unit: '–' },
        { key: 'T3', label: 'T max', unit: 'K' },
      ] }],
      expansion: [{ key: 'eta_e', label: 'η exp.', unit: '–' }],
      exhaust: [],
      plant: [...gasFields, { key: 'eta_comb', label: 'η comb.', unit: '–' }, scaleChoice('air'), ...fuelFields],
    },
    defaults: { P1: 100, T1: 300, r: 18, heatin: 'rc', rc: 2, T3: 2000, eta_c: 1, eta_e: 1, eta_comb: 1, gas: 'air', scale: 'W_net', W_net: 100, fuel: 'diesel', LHV: 43000 },
    kpis: ['eta_th', 'eta_overall', 'w_net', 'q_in', 'mep'],
  },
  refrigeration: {
    name: 'Refrigeration',
    fluid: 'R134a',
    nodes: [
      { role: 'compressor', type: 'compressor', x: 650, y: 250 },
      { role: 'condenser', type: 'condenser', x: 400, y: 105 },
      { role: 'valve', type: 'valve', x: 150, y: 250 },
      { role: 'evaporator', type: 'evaporator', x: 400, y: 365 },
    ],
    loop: ['compressor', 'condenser', 'valve', 'evaporator'],
    states: ['2', '3', '4', '1'],
    heat: { evaporator: 'in', condenser: 'out' },
    fields: {
      compressor: [{ key: 'eta_c', label: 'η comp.', unit: '–' }],
      condenser: [
        { key: 'condset', label: 'Set', choice: [
          { key: 'P_cond', label: 'P', unit: 'kPa' },
          { key: 'T_cond', label: 'T sat', unit: '°C' },
        ] },
        { key: 'subcool', label: 'Subcool', unit: 'K' },
      ],
      valve: [],
      evaporator: [
        { key: 'evapset', label: 'Set', choice: [
          { key: 'P_evap', label: 'P', unit: 'kPa' },
          { key: 'T_evap', label: 'T sat', unit: '°C' },
        ] },
        { key: 'superheat', label: 'Superheat', unit: 'K' },
      ],
      plant: [{ key: 'loadset', label: 'Size by', choice: [
        { key: 'Q_L', label: 'Cooling load', unit: 'kW' },
        { key: 'm_dot', label: 'ṁ R134a', unit: 'kg/s' },
      ] }],
    },
    defaults: { condset: 'P_cond', P_cond: 800, T_cond: 35, subcool: 0, evapset: 'P_evap', P_evap: 140, T_evap: -10, superheat: 0, eta_c: 0.8, loadset: 'Q_L', Q_L: 10, m_dot: 0.05 },
    kpis: ['cop', 'q_L', 'w_c', 'q_H'],
  },
}

// Turn the UI's input object (with choice selectors) into solver inputs.
export function toSolverInputs(cycleKey, ui) {
  const c = CYCLES[cycleKey]
  const out = {}
  const all = Object.values(c.fields).flat()
  for (const f of all) {
    if (f.choice) {
      const pick = ui[f.key]
      for (const o of f.choice) out[o.key] = o.key === pick ? num(ui[o.key]) : null
    } else if (f.options) {
      out[f.key] = ui[f.key]
    } else {
      if (f.showIf && !f.showIf(ui)) continue
      out[f.key] = num(ui[f.key])
    }
  }
  return out
}

const num = (v) => (v === '' || v === undefined || v === null || Number.isNaN(+v) ? null : +v)

// Check that the drawn canvas is the cycle the solver knows.
// Returns { ok, roleToNode, message }.
export function matchTopology(cycleKey, nodes, edges) {
  const c = CYCLES[cycleKey]
  const want = c.loop.map((r) => c.nodes.find((n) => n.role === r).type)
  const later = nodes.filter((n) => COMPONENTS[n.type]?.later)
  if (later.length)
    return { ok: false, message: `${COMPONENTS[later[0].type].name} is coming in v2. Remove it to solve.` }
  const count = (arr) => arr.reduce((m, t) => ((m[t] = (m[t] || 0) + 1), m), {})
  const have = count(nodes.map((n) => n.type))
  const need = count(want)
  for (const t of Object.keys(need)) {
    if ((have[t] || 0) < need[t]) return { ok: false, message: `Add a ${COMPONENTS[t].name.toLowerCase()}.` }
  }
  for (const t of Object.keys(have)) {
    if ((have[t] || 0) > (need[t] || 0))
      return { ok: false, message: `Extra ${COMPONENTS[t].name.toLowerCase()}: multistage cycles arrive in v2.` }
  }
  const next = Object.fromEntries(edges.map((e) => [e.from, e.to]))
  for (const start of nodes.filter((n) => n.type === want[0])) {
    const roleToNode = {}
    let cur = start.id
    let ok = true
    for (let i = 0; i < want.length; i++) {
      const node = nodes.find((n) => n.id === cur)
      if (!node || node.type !== want[i]) { ok = false; break }
      roleToNode[c.loop[i]] = node.id
      cur = next[cur]
      if (!cur) { ok = false; break }
    }
    if (ok && cur === start.id) return { ok: true, roleToNode }
  }
  const open = nodes.find((n) => !next[n.id])
  if (open) return { ok: false, message: `Connect the ${(open.label || COMPONENTS[open.type].name).toLowerCase()} outlet.` }
  return { ok: false, message: `Connect the parts in cycle order: ${want.map((t) => COMPONENTS[t].name).join(' → ')}.` }
}

export function templateGraph(cycleKey) {
  const c = CYCLES[cycleKey]
  const nodes = c.nodes.map((n, i) => ({ id: `${cycleKey}-${i}`, ...n }))
  const id = (role) => nodes.find((n) => n.role === role).id
  const edges = c.loop.map((r, i) => ({ from: id(r), to: id(c.loop[(i + 1) % c.loop.length]) }))
  return { nodes, edges }
}
