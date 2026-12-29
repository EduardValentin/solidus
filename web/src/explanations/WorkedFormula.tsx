import { Equation } from './Equation.tsx'
import type { FigureExplanation } from '../api/explanations.ts'
import { periodLabel } from './periodLabel.ts'
import { CellWords, DataTable } from '../ui/DataTable.tsx'
import { SectionHeading } from '../ui/Panel.tsx'
import { withUnit } from './withUnit.ts'

type Formula = NonNullable<FigureExplanation['formula']>
type Props = { ticker: string; periodType: string; unit: string; formula: Formula }

export function WorkedFormula({ ticker, periodType, unit, formula }: Props) {
  const period = periodLabel(formula.fiscal_year, formula.fiscal_quarter, periodType)
  return (
    <section>
      <div className="mt-4 mb-1">
        <SectionHeading
          as="h4"
          size="group"
          title={
            <>
              How it was worked out for {ticker}, {period}
            </>
          }
        />
      </div>
      <Equation text={formula.text} />
      <DataTable
        unit="Input"
        caption="Calculation"
        columns={[{ key: 'value', label: 'Value' }]}
        rows={formula.inputs.map((input, index) => ({
          key: String(index),
          label: input.label,
          values: { value: inputValue(input) },
        }))}
      />
      <p className="mt-2 text-heading font-semibold tabular-nums">
        Result, {period}: {withUnit(formula.result_text, unit)}
      </p>
    </section>
  )
}

function inputValue({ counted_as_zero, value, text, unit }: Formula['inputs'][number]) {
  if (counted_as_zero) return <CellWords>not reported, counted as zero</CellWords>
  return value === null ? <CellWords>{text}</CellWords> : withUnit(text, unit)
}
