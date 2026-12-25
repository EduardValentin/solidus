import { useRef, useState } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Select } from '../../ui/Select.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { quickRanges, rangeWords, type ChartRange } from './chartRange.ts'
import type { Chart } from './useChart.ts'

type Props = { periods: PanelData['periods']; chart: Chart }

/** The chart's range in words, under the plot; pressing it asks for another. */
export function RangeControl({ periods, chart }: Props) {
  const [open, setOpen] = useState(false)
  const button = useRef<HTMLButtonElement>(null)
  const words = rangeWords(chart.shown.periods)

  function closed() {
    setOpen(false)
    button.current!.focus()
  }

  function apply(range: ChartRange) {
    chart.chooseRange(range)
    setOpen(false)
  }

  return (
    <>
      <Button
        ref={button}
        variant="plain"
        aria-haspopup="dialog"
        aria-label={`Chart range ${words}`}
        className="self-center px-4 text-size-note text-accent"
        onClick={() => setOpen(true)}
      >
        {words}
        <span aria-hidden="true">⌄</span>
      </Button>
      <Dialog open={open} title="Chart range" closeBesideTitle="Cancel" onClose={closed}>
        {open && <Choices periods={periods} chart={chart} onApply={apply} />}
      </Dialog>
    </>
  )
}

function Choices({ periods, chart, onApply }: Props & { onApply: (range: ChartRange) => void }) {
  const labels = periods.map((period) => period.label)
  const [ends, setEnds] = useState({ from: chart.shown.periods[0].label, to: chart.shown.periods.at(-1)!.label })
  const offered = quickRanges(periods.length, chart.perYear)
  const inForce = presetInForce(chart.range, offered)
  const isAfter = (one: string, other: string) => labels.indexOf(one) > labels.indexOf(other)
  const options = labels.map((label) => <option key={label}>{label}</option>)

  return (
    <>
      <fieldset className="m-0 mb-16 flex min-w-0 flex-wrap justify-between gap-4 border-0 p-0">
        <legend>
          <VisuallyHidden>Latest</VisuallyHidden>
        </legend>
        {offered.map((range) => (
          <Button
            key={presetWords(range)}
            variant="plain"
            aria-pressed={range === inForce}
            className="px-4 text-accent aria-pressed:bg-active"
            onClick={() => onApply(range)}
          >
            {presetWords(range)}
          </Button>
        ))}
      </fieldset>
      <div className="flex flex-wrap items-center justify-between gap-12">
        <Select
          label="From"
          value={ends.from}
          onChange={({ target: { value: from } }) => setEnds({ from, to: isAfter(from, ends.to) ? from : ends.to })}
        >
          {options}
        </Select>
        <Select
          label="To"
          value={ends.to}
          onChange={({ target: { value: to } }) => setEnds({ from: isAfter(ends.from, to) ? to : ends.from, to })}
        >
          {options}
        </Select>
        <Button className="px-14" onClick={() => onApply(ends)}>
          Apply
        </Button>
      </div>
    </>
  )
}

/** The offered range that is chosen. One of more years than there are draws everything, as All does. */
function presetInForce(chosen: ChartRange, offered: ChartRange[]) {
  if (chosen !== 'all' && 'from' in chosen) return undefined
  return offered.find((each) => presetWords(each) === presetWords(chosen)) ?? 'all'
}

function presetWords(range: ChartRange) {
  if (range === 'all' || 'from' in range) return 'All'
  return range.last === 1 ? '1 year' : `${range.last} years`
}
