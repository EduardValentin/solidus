const WIDTH = 102
const HEIGHT = 36
const BASELINE = 35
const TALLEST = 34
const BAR_SHARE = 0.68

const rounded = (value: number) => Number(value.toFixed(2))

export function MiniBars({ values }: { values: (number | null)[] }) {
  const slot = WIDTH / values.length
  const largest = Math.max(0, ...values.map((value) => value ?? 0))

  return (
    <svg aria-hidden="true" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="block w-mini-phone tablet:w-mini">
      {values.map((value, index) => {
        if (value === null) return null
        const height = largest > 0 ? (Math.max(0, value) / largest) * TALLEST : 0
        return (
          <rect
            key={index}
            x={rounded(index * slot + (slot * (1 - BAR_SHARE)) / 2)}
            y={rounded(BASELINE - height)}
            width={rounded(slot * BAR_SHARE)}
            height={rounded(height)}
            className={index === values.length - 1 ? 'fill-latest-one' : 'fill-series-one'}
          />
        )
      })}
    </svg>
  )
}
