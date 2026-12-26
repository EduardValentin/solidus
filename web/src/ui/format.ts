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

export function axisTick(value: number, unit: string, currency = false): string {
  const amount = Math.abs(value)
  if (unit === 'percent') return signed(value, amount.toFixed(0), '', '%')
  if (unit === 'USD per share') return signed(value, amount.toFixed(2), '$')
  if (unit === 'USD' || unit === 'shares' || unit === 'count') {
    const { size, letter } = scaleOf(amount)
    return signed(value, `${Number((amount / size).toFixed(2))}${letter}`, currency && unit === 'USD' && amount !== 0 ? '$' : '')
  }
  return signed(value, String(Number(amount.toFixed(2))))
}

const NAMED_UNITS: Record<string, string> = { USD: 'USD millions', shares: 'millions', percent: '%' }
const UNIT_WORDS: Record<string, string> = { percent: '%', 'USD per share': '$', shares: '', count: '' }
const LEAST_SHORTENED_COUNT = 10_000

/** How the labels of one axis are written, on the scale of its largest value, and the unit to name once beside them. */
export function markScale(values: (number | null)[], unit: string): { label: (value: number) => string; unit: string } {
  const largest = Math.max(0, ...values.map((value) => Math.abs(value ?? 0)))
  if (unit === 'count' && largest < LEAST_SHORTENED_COUNT) {
    return { label: (value) => signed(value, Math.abs(value).toLocaleString('en-US')), unit: '' }
  }
  if (unit === 'USD' || unit === 'shares' || unit === 'count') {
    const { size, letter } = scaleOf(largest)
    return { label: (value) => oneDecimal(value / size), unit: `${unit === 'USD' ? '$' : ''}${letter}` }
  }
  return { label: (value) => shortFigure(value, unit).replace('$', ''), unit: UNIT_WORDS[unit] ?? unit }
}

const MILLION = 1e6

const FIGURE_FORMATS: Record<string, { decimals: number; scale?: number; before?: string; after?: string }> = {
  USD: { decimals: 0, scale: MILLION },
  shares: { decimals: 1, scale: MILLION },
  'USD per share': { decimals: 2, before: '$' },
  percent: { decimals: 1, after: '%' },
  days: { decimals: 0 },
  count: { decimals: 0 },
}

/** A projection's figure in a table cell, to the precision of the service's built tables; ratios take one decimal. */
export function formatFigure(value: number | null, unit: string): string {
  if (value === null) return '—'
  const { decimals, scale = 1, before, after } = FIGURE_FORMATS[unit] ?? { decimals: 1 }
  // Intl rounds the number's decimal writing half up, as the service does; toFixed rounds its binary value.
  const size = (Math.abs(value) / scale).toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })
  return signed(value, size, before, after)
}

const FIGURE_UNIT_WORDS: Record<string, string> = {
  USD: 'US dollars, millions',
  shares: 'millions',
  'USD per share': 'US dollars per share',
}

/** The unit written under a row's label. */
export const rowUnitWords = (unit: string) => FIGURE_UNIT_WORDS[unit] ?? unit

const STORED_UNIT_WORDS: Record<string, string> = { USD: 'US dollars', 'USD per share': 'US dollars per share' }

/** The unit of the unscaled number a field holds. */
export const storedUnitWords = (unit: string) => STORED_UNIT_WORDS[unit] ?? unit

/** The unit of a figure as the service formats it, named beside its values or its row. */
export function unitWords(unit: string | null): string {
  return unit ? (NAMED_UNITS[unit] ?? unit) : ''
}

/** An amount of estimated money; only a measured zero may read as zero. */
export function dollars(amount: number): string {
  if (amount > 0 && amount < 0.01) return 'under $0.01'
  return amount.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
}

/** A table cell of the service, its negative sign written as the minus sign. */
export const withMinusSign = (text: string) => text.replace(/^-(?=[$\d.])/, '−')

export function signedPercent(pct: number): string {
  const size = Math.abs(pct).toFixed(1)
  return size === '0.0' ? '0.0%' : `${pct > 0 ? '+' : '−'}${size}%`
}

/** Which way a change goes, as it reads at one decimal: what shows as 0.0% goes neither way. */
export function changeTone(pct: number): 'gain' | 'loss' | 'neutral' {
  const shown = Number(pct.toFixed(1))
  return shown > 0 ? 'gain' : shown < 0 ? 'loss' : 'neutral'
}

export function changeWords(headline: {
  unit: string | null
  value: number
  previous: number | null
  previous_period: string | null
  change_pct: number | null
}): string {
  const { value, previous, change_pct, previous_period } = headline
  const unit = headline.unit ?? ''
  const period = (previous_period ?? '').replace(/^Year ended/, 'year ended')
  if (change_pct !== null) return `${growthWords(change_pct)} vs ${period}`
  if (previous === null) return ''
  const before = shortFigure(previous, unit)
  if (shortFigure(value, unit) === before) return `No change vs ${period}`
  return `${value > previous ? 'Up' : 'Down'} from ${before} vs ${period}`
}

export function growthWords(pct: number): string {
  const size = Math.abs(pct).toFixed(1)
  if (size === '0.0') return 'No change'
  return `${pct > 0 ? 'Up' : 'Down'} ${size}%`
}

function signed(value: number, size: string, before = '', after = ''): string {
  return `${value < 0 && /[1-9]/.test(size) ? '−' : ''}${before}${size}${after}`
}

function scaleOf(amount: number) {
  return SCALES.find(({ size }) => Math.round(amount / size) < 1000) ?? SCALES[SCALES.length - 1]
}

function scaled(amount: number): string {
  const { size, letter, decimals } = scaleOf(amount)
  return `${(amount / size).toFixed(decimals)}${letter}`
}

// Only a measured zero may read as zero.
function oneDecimal(value: number): string {
  const rounded = Math.abs(value).toFixed(1)
  const size = rounded === '0.0' && value !== 0 ? String(Number(Math.abs(value).toPrecision(1))) : rounded
  return signed(value, size)
}

/** A date without a time, such as a period's end, whatever the reader's time zone. */
export function calendarDay(date: string): string {
  return new Date(date).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
}

export function day(moment: string): string {
  return new Date(moment).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

export const tokens = (count: number) => count.toLocaleString('en-US')

export const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

export const counted = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`

/** When a run did something, to the minute, in the reader's time zone. */
export function runTime(moment: string): string {
  return new Date(moment).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
}

/** The time of day, in the reader's time zone. */
export function clockTime(moment: string, seconds = false): string {
  return new Date(moment).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: seconds ? '2-digit' : undefined })
}
