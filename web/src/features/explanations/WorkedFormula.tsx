import type { FigureExplanation } from '../../api/explanations.ts'
import { periodLabel } from './periodLabel.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { PART_HEADING } from './styles.ts'
import { withUnit } from './withUnit.ts'

type Formula = NonNullable<FigureExplanation['formula']>
type Props = { ticker: string; periodType: string; unit: string; formula: Formula }

export function WorkedFormula({ ticker, periodType, unit, formula }: Props) {
  const period = periodLabel(formula.fiscal_year, formula.fiscal_quarter, periodType)
  return (
    <section>
      <h4 className={PART_HEADING}>
        How it was worked out for {ticker}, {period}
      </h4>
      <p>{formula.text}</p>
      <DataTable
        unit="Input"
        caption="Calculation"
        columns={[{ key: 'value', label: 'Value' }]}
        rows={formula.inputs.map((input, index) => ({
          key: String(index),
          label: input.label,
          values: [inputValue(input)],
        }))}
      />
      <p>
        Result, {period}: {withUnit(formula.result_text, unit)}
      </p>
    </section>
  )
}

function inputValue({ counted_as_zero, value, text, unit }: Formula['inputs'][number]) {
  if (counted_as_zero) return 'not reported, counted as zero'
  return value === null ? text : withUnit(text, unit)
}
