import type { Run } from '../../api/runs.ts'
import { sentence } from '../../ui/format.ts'

/** A kind of run in words; a run has no label for its kind. */
export function kindName(kind: string) {
  return sentence(kind.replaceAll('_', ' '))
}

/** What a run did, in words: its kind, or the one agent it ran. */
export function workName(work: string) {
  const [kind, agent] = work.split('/')
  return kindName(agent ? agent.replaceAll('-', ' ') : kind)
}

/** The company and the kind in words, such as `NKE · Close gaps`. */
export function runTitle({ company, kind }: Run) {
  return `${company} · ${kindName(kind)}`
}
