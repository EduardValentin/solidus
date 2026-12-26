import type { RunAsk } from '../runs/useRunAsk.tsx'

const SENTENCE =
  'Writes every section and the nine standard judgments. It uses the linked peers, or picks three or four from the annual report when none is linked.'

export const researchLabel = (researched: boolean) => (researched ? 'Research again' : 'Research this company')

export const researchRun = (ticker: string, researched: boolean): RunAsk => ({
  title: researchLabel(researched),
  sentence: SENTENCE,
  kind: 'research',
  company: ticker,
  request: {},
})
