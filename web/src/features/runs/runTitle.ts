import type { Run } from '../../api/runs.ts'

/** A kind of run in words; a run has no label for its kind. */
export function kindName(kind: string) {
  const words = kind.replaceAll('_', ' ')
  return `${words.charAt(0).toUpperCase()}${words.slice(1)}`
}

/** The company and the kind in words, such as `NKE · Close gaps`. */
export function runTitle({ company, kind }: Run) {
  return `${company} · ${kindName(kind)}`
}
