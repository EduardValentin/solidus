import type { Run } from '../../api/runs.ts'

type Step = Run['steps'][number]

const FIXED: Record<string, string> = {
  'peers.link': 'Link the peers',
  'peers.pick': 'Pick the peers',
  'peers.load': 'Load the peers',
  summary: 'Sum up the gaps',
  refresh: 'Refresh the data',
  kpis_by_rule: 'Read KPIs by rule',
  kpi_reader: 'Read KPIs from documents',
  propose: 'Propose the projection',
  fix: 'Fix the projection',
  confirm: 'Confirm the result',
}

/** The sections one writer step holds, as the service keys them. */
function subject(name: string) {
  if (name.startsWith('calls.')) return `earnings call ${name.slice('calls.'.length).replace('Q', ' Q')}`
  if (name === 'call_trends') return 'trends across calls'
  if (name === 'competitors') return 'competitors section'
  return name === 'verdict' ? name : `${name} sections`
}

const words = (key: string) => key.replace(/[._]/g, ' ')

const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

function target([kind, ...rest]: string[]) {
  if (kind === 'panel') return 'a panel'
  if (kind === 'statement') return `the ${words(rest.join('.'))}`
  return words(rest.at(-1)!)
}

function review(parts: string[]) {
  const reviewer = parts.at(-1)!
  const round = Number(parts.at(-2)) + 1
  const of = `the ${subject(parts.slice(0, -2).join('.'))}`
  const task = reviewer === 'fact-checker' ? `Check the facts of ${of}` : `Review the prose of ${of}`
  return round > 1 ? `${task}, round ${round}` : task
}

const WORK: Record<string, (parts: string[]) => string> = {
  collect: (parts) => `Close the gaps of ${parts.join('.')}`,
  judge: (parts) => `Judge ${target(parts)}`,
  write: (parts) => `Write the ${subject(parts.join('.'))}`,
  review,
  fix: (parts) => `Fix the ${subject(parts.slice(0, -1).join('.'))}, round ${parts.at(-1)}`,
  withhold: (parts) => `Withhold failed text of the ${subject(parts.join('.'))}`,
  cut: (parts) => `Cut failed statements from the ${subject(parts.join('.'))}`,
  close: (parts) => `Finish the ${subject(parts.join('.'))}`,
}

/** A step in words. The service names a step by its key when it has no label of its own. */
export function stepName({ key, label, agent }: Step): string {
  if (label !== key) return label
  if (key === 'agent' && agent) return sentence(words(agent).replaceAll('-', ' '))
  if (FIXED[key]) return FIXED[key]
  const [work, ...parts] = key.split('.')
  return parts.length > 0 && WORK[work] ? WORK[work](parts) : sentence(words(key))
}
