import type { Run } from '../../api/runs.ts'

/** The company and the kind in words, such as `NKE · Close gaps`; a run has no label for its kind. */
export function runTitle({ company, kind }: Run) {
  const words = kind.replaceAll('_', ' ')
  return `${company} · ${words.charAt(0).toUpperCase()}${words.slice(1)}`
}
