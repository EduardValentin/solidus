import type { RunAsk } from '../runs/useRunAsk.tsx'

const SENTENCE =
  'Full research and nine judgments. Uses linked peers or selects 3–4 from the annual report.'

export const researchLabel = (researched: boolean) => (researched ? 'Research again' : 'Start research')

export const researchRun = (ticker: string, researched: boolean): RunAsk => ({
  title: researchLabel(researched),
  sentence: SENTENCE,
  kind: 'research',
  company: ticker,
  request: {},
})
