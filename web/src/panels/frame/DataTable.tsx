import type { PanelData } from '../../api/panels.ts'

const UNIT_WORDS: Record<string, string> = { USD: 'USD millions', shares: 'Shares millions', percent: '%' }

const unitWords = (unit: string | null) => (unit ? (UNIT_WORDS[unit] ?? unit) : '')

const CELL = 'border-b border-border p-10'
const ROW_HEADING = `${CELL} sticky left-0 min-w-row-label max-w-label-limit whitespace-normal bg-panel text-left font-label max-tablet:min-w-phone-label`
const NEWEST = 'bg-[var(--color-current)] text-newest'

export function DataTable({ title, data }: { title: string; data: PanelData }) {
  const series = data.series.filter((each) => each.missing === null)
  const units = new Set(series.map((each) => unitWords(each.unit)))
  const shared = units.size === 1 ? [...units][0] : null

  return (
    <div
      role="region"
      aria-label={title}
      // A region that scrolls sideways has to take the keyboard.
      // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex
      tabIndex={0}
      className="my-12 max-w-full overflow-auto p-4 focus-visible:[outline-offset:calc(-1*var(--size-focus))]"
    >
      <table className="w-full border-separate border-spacing-0 whitespace-nowrap text-right text-size-note">
        <thead className="text-muted">
          <tr>
            <th scope="col" className={ROW_HEADING}>
              {shared || 'Figure'}
            </th>
            {data.periods.toReversed().map((period, index) => (
              <th key={period.label} scope="col" className={`${CELL} font-label ${index === 0 ? NEWEST : ''}`}>
                {period.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {series.map((each) => (
            <tr key={each.key}>
              <th scope="row" className={ROW_HEADING}>
                {shared === null && each.unit ? `${each.label} (${unitWords(each.unit)})` : each.label}
              </th>
              {each.points.toReversed().map((point, index) => (
                <td key={data.periods.at(-1 - index)?.label} className={`${CELL} ${index === 0 ? NEWEST : ''}`}>
                  {point.text}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
