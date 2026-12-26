const WIDTH = 102
const HEIGHT = 36
const BASELINE = 35
const TALLEST = 34
const BAR_SHARE = 0.68

const rounded = (value: number) => Number(value.toFixed(2))

export function MiniBars({
  values,
  className = 'w-20 medium:w-24',
}: {
  values: (number | null)[]
  className?: string
}) {
  const slot = WIDTH / values.length
  const known = values.filter((value) => value !== null)
  const lowest = Math.min(0, ...known)
  const span = Math.max(0, ...known) - lowest
  const perUnit = span > 0 ? TALLEST / span : 0
  const zero = BASELINE + lowest * perUnit

  return (
    <svg aria-hidden="true" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className={`block ${className}`}>
      {values.map((value, index) => {
        if (value === null) return null
        const height = Math.abs(value) * perUnit
        return (
          <rect
            key={index}
            x={rounded(index * slot + (slot * (1 - BAR_SHARE)) / 2)}
            y={rounded(value < 0 ? zero : zero - height)}
            width={rounded(slot * BAR_SHARE)}
            height={rounded(height)}
            data-latest={index === values.length - 1 || undefined}
            className="fill-series data-latest:fill-accent"
          />
        )
      })}
      {lowest < 0 && <line x1={0} x2={WIDTH} y1={rounded(zero)} y2={rounded(zero)} className="stroke-edge" />}
    </svg>
  )
}
