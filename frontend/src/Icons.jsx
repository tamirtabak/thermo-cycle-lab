// Component symbols, drawn in a 60 x 44 box. Heat parts in red/blue.
const S = { fill: 'none', stroke: 'currentColor', strokeWidth: 2.2, strokeLinejoin: 'round', strokeLinecap: 'round' }
const HOT = 'var(--hot)'
const COLD = 'var(--cold)'

export const ICONS = {
  pump: (
    <g {...S}>
      <circle cx="30" cy="22" r="17" />
      <path d="M21 31 L41 22 L21 13" />
    </g>
  ),
  boiler: (
    <g {...S} stroke={HOT}>
      <rect x="4" y="6" width="52" height="32" rx="4" />
      <path d="M24 33c-3-7 6-8 4-17 6 5 9 10 6 17" />
    </g>
  ),
  turbine: (
    <g {...S}>
      <path d="M6 15 L54 4 L54 40 L6 29 Z" />
      <path d="M14 22 H46" strokeDasharray="3 4" />
    </g>
  ),
  compressor: (
    <g {...S}>
      <path d="M6 4 L54 15 L54 29 L6 40 Z" />
      <path d="M14 22 H46" strokeDasharray="3 4" />
    </g>
  ),
  condenser: (
    <g {...S} stroke={COLD}>
      <rect x="4" y="6" width="52" height="32" rx="4" />
      <path d="M10 22 l6-8 6 16 6-16 6 16 6-16 6 8" />
    </g>
  ),
  evaporator: (
    <g {...S} stroke={COLD}>
      <rect x="4" y="6" width="52" height="32" rx="4" />
      <path d="M12 15 h36 M12 22 h36 M12 29 h36" />
    </g>
  ),
  combustor: (
    <g {...S} stroke={HOT}>
      <rect x="4" y="8" width="52" height="28" rx="14" />
      <path d="M26 31c-2-6 5-6 3-14 5 4 7 8 5 14" />
    </g>
  ),
  cooler: (
    <g {...S} stroke={COLD}>
      <rect x="4" y="8" width="52" height="28" rx="4" />
      <path d="M16 14 v16 M30 14 v16 M44 14 v16 M10 22 h40" />
    </g>
  ),
  valve: (
    <g {...S}>
      <path d="M8 10 L30 22 L8 34 Z M52 10 L30 22 L52 34 Z" />
      <path d="M30 22 V6 M22 6 H38" />
    </g>
  ),
  piston: (
    <g {...S}>
      <path d="M14 4 V40 H46 V4" />
      <rect x="16" y="18" width="28" height="8" fill="currentColor" />
      <path d="M30 26 V44" />
    </g>
  ),
  spark: (
    <g {...S} stroke={HOT}>
      <circle cx="30" cy="22" r="17" />
      <path d="M33 8 L24 24 H32 L27 36" />
    </g>
  ),
  heatx: (
    <g {...S}>
      <circle cx="30" cy="22" r="17" />
      <path d="M10 22 l7-8 7 16 7-16 7 16 5-8" />
    </g>
  ),
  regen: (
    <g {...S}>
      <rect x="4" y="6" width="52" height="32" rx="4" />
      <path d="M10 16 H50 M50 28 H10" />
      <path d="M44 12 l6 4 -6 4 M16 24 l-6 4 6 4" />
    </g>
  ),
  fwh: (
    <g {...S}>
      <rect x="4" y="10" width="52" height="24" rx="12" />
      <path d="M30 2 V16" />
      <path d="M26 12 l4 4 4-4" />
    </g>
  ),
  solar: (
    <g {...S} stroke={HOT}>
      <circle cx="30" cy="22" r="8" />
      <path d="M30 4v6 M30 34v6 M12 22h6 M42 22h6 M17 9l4 4 M39 31l4 4 M43 9l-4 4 M21 31l-4 4" />
    </g>
  ),
}

export function Icon({ type, size = 44 }) {
  return (
    <svg viewBox="0 0 60 44" width={size * 1.36} height={size} aria-hidden="true">
      {ICONS[type]}
    </svg>
  )
}
