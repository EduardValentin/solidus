/** The run an address names, as `?run=7`; an unusable value names none. */
export function namedRunId(params: URLSearchParams): number | undefined {
  const value = params.get('run') ?? ''
  return /^[1-9]\d*$/.test(value) ? Number(value) : undefined
}
