import { useExplainFigure } from '../../api/explanations.ts'
import { Explanation } from './Explanation.tsx'
import { ReadState } from '../../ui/ReadState.tsx'

export type ExplainedFigureRef = {
  ticker: string
  figure: { source: string; name: string }
  periodType: string
}

/** The opened explanation of one figure; rendering it reads it from the service. */
type Props = ExplainedFigureRef & { named?: string }

export function FigureExplanationContent({ ticker, figure, periodType, named }: Props) {
  const read = useExplainFigure(ticker, figure, periodType, true)
  return <ReadState read={read}>{(explanation) => <Explanation explanation={explanation} named={named} />}</ReadState>
}
