const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

const SCALES = [
  { size: 1, letter: '', decimals: 0 },
  { size: 1e3, letter: 'K', decimals: 0 },
  { size: 1e6, letter: 'M', decimals: 0 },
  { size: 1e9, letter: 'B', decimals: 1 },
]

export function age(moment: string): string {
  const elapsed = Date.now() - new Date(moment).getTime()
  if (elapsed < MINUTE) return 'just now'
  if (elapsed < HOUR) return `${Math.floor(elapsed / MINUTE)}m ago`
  if (elapsed < DAY) return `${Math.floor(elapsed / HOUR)}h ago`
  return `${Math.floor(elapsed / DAY)}d ago`
}

export function shortFigure(value: number, unit: string): string {
  if (unit === 'percent') return `${value.toFixed(1)}%`
  if (unit === 'USD') return dollars(value, scaled(Math.abs(value)))
  if (unit === 'USD per share') return dollars(value, Math.abs(value).toFixed(2))
  return value.toFixed(1)
}

export function growthWords(pct: number): string {
  const size = Math.abs(pct).toFixed(1)
  if (size === '0.0') return 'No change'
  return `${pct > 0 ? 'Up' : 'Down'} ${size}%`
}

function dollars(value: number, size: string): string {
  return `${value < 0 && /[1-9]/.test(size) ? '-' : ''}$${size}`
}

function scaled(amount: number): string {
  const largest = SCALES[SCALES.length - 1]
  const scale = SCALES.find(({ size }) => Math.round(amount / size) < 1000) ?? largest
  return `${(amount / scale.size).toFixed(scale.decimals)}${scale.letter}`
}

export function day(moment: string): string {
  return new Date(moment).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}
