import { useState, useRef } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { RangeTrigger } from '../../ui/ChartFrame.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Select } from '../../ui/Field.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { periodsIn, quickRanges, rangeWords, type ChartRange } from './chartRange.ts'
import type { Chart } from './useChart.ts'

type Props = { periods: PanelData['periods']; chart: Chart }

export function RangeControl({ periods, chart }: Props) {
  const button = useRef<HTMLButtonElement>(null)
  const [staged, setStaged] = useState<ChartRange | null>(null)
  const offered = quickRanges(periods.length, chart.perYear)
  const options = offered.map((each) => ({ value: preset(each)!, label: preset(each)! }))
  const choice = preset(staged)
  const [from, to] = periodsIn(staged ?? chart.range, periods, chart.perYear)
  const labels = periods.map(({ label }) => <option key={label}>{label}</option>)
  const cancel = () => setStaged(null)
  const apply = () => {
    if (staged) chart.chooseRange(staged)
    cancel()
  }

  return (
    <>
      <RangeTrigger ref={button} range={rangeWords(chart.shown.periods)} onOpen={() => setStaged(chart.range)} />
      <Dialog
        finalFocus={button}
        open={!!staged}
        title="Chart range"
        onClose={cancel}
        footer={
          <>
            <Button variant="plain" onClick={cancel}>
              Cancel
            </Button>
            <Button variant="primary" onClick={apply}>
              Apply range
            </Button>
          </>
        }
      >
        <SegmentedControl
          label="Latest"
          equal
          options={options}
          value={choice && !options.some((o) => o.value === choice) ? 'All' : choice}
          onChange={(value) => setStaged(offered.find((each) => preset(each) === value)!)}
        />
        <div className="mt-4 grid grid-cols-2 gap-3">
          <Select
            label="From"
            value={periods[from].label}
            onChange={({ target }) =>
              setStaged({ from: target.value, to: periods[Math.max(target.selectedIndex, to)].label })
            }
          >
            {labels}
          </Select>
          <Select
            label="To"
            value={periods[to].label}
            onChange={({ target }) =>
              setStaged({ from: periods[Math.min(target.selectedIndex, from)].label, to: target.value })
            }
          >
            {labels}
          </Select>
        </div>
      </Dialog>
    </>
  )
}

function preset(range: ChartRange | null) {
  if (range === 'all') return 'All'
  return range && 'last' in range ? range.last + 'Y' : null
}
