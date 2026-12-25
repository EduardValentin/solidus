import type { FigureExplanation } from '../../api/explanations.ts'
import { periodLabel } from './periodLabel.ts'
import { CELL, PART_HEADING, TABLE } from './styles.ts'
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
      <table className={TABLE}>
        <thead className="text-muted">
          <tr>
            <th scope="col" className={CELL}>
              Input
            </th>
            <th scope="col" className={CELL}>
              Value
            </th>
          </tr>
        </thead>
        <tbody>
          {formula.inputs.map((input, place) => (
            <tr key={place}>
              <th scope="row" className={`${CELL} font-label`}>
                {input.label}
              </th>
              <td className={CELL}>{inputValue(input)}</td>
            </tr>
          ))}
        </tbody>
      </table>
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
