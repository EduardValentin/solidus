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
  const amount = Math.abs(value)
  if (unit === 'percent') return signed(value, amount.toFixed(1), '', '%')
  if (unit === 'USD') return signed(value, scaled(amount), '$')
  if (unit === 'USD per share') return signed(value, amount.toFixed(2), '$')
  if (unit === 'shares' || unit === 'count') return signed(value, scaled(amount))
  return signed(value, amount.toFixed(unit === 'ratio' ? 2 : unit === 'days' ? 0 : 1))
}

export function axisTick(value: number, unit: string): string {
  const amount = Math.abs(value)
  if (unit === 'percent') return signed(value, amount.toFixed(0), '', '%')
  if (unit === 'USD per share') return signed(value, amount.toFixed(2), '$')
  if (unit === 'USD' || unit === 'shares' || unit === 'count') {
    return signed(value, scaled(amount).replace(/\.0(?=[KMB]$)/, ''))
  }
  return signed(value, String(Number(amount.toFixed(2))))
}

export function changeWords(headline: {
  unit: string | null
  value: number
  previous: number | null
  change_pct: number | null
}): string {
  const { value, previous, change_pct } = headline
  const unit = headline.unit ?? ''
  if (change_pct !== null) return growthWords(change_pct)
  if (previous === null) return ''
  const before = shortFigure(previous, unit)
  if (unit !== 'percent') return `From ${before}`
  if (shortFigure(value, unit) === before) return 'No change'
  return `${value > previous ? 'Up' : 'Down'} from ${before}`
}

export function growthWords(pct: number): string {
  const size = Math.abs(pct).toFixed(1)
  if (size === '0.0') return 'No change'
  return `${pct > 0 ? 'Up' : 'Down'} ${size}%`
}

function signed(value: number, size: string, before = '', after = ''): string {
  return `${value < 0 && /[1-9]/.test(size) ? '−' : ''}${before}${size}${after}`
}

function scaled(amount: number): string {
  const largest = SCALES[SCALES.length - 1]
  const scale = SCALES.find(({ size }) => Math.round(amount / size) < 1000) ?? largest
  return `${(amount / scale.size).toFixed(scale.decimals)}${scale.letter}`
}
