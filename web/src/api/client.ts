import { apiUrl } from '../app/basePath.ts'

export class ApiError extends Error {
  readonly status: number
  readonly reasons: string[]

  constructor(status: number, message: string, reasons: string[]) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.reasons = reasons
  }
}

const MOST_RETRIES = 3

/** What the service does not know stays unknown, so its sentence shows at once. */
export const retryUnlessUnknown = (failures: number, error: Error) =>
  !(error instanceof ApiError && error.status === 404) && failures < MOST_RETRIES

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    apiUrl(path),
    body === undefined
      ? { method }
      : { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) },
  )
  const answer = await response.json().catch(() => undefined)
  if (!response.ok || answer === undefined) {
    throw new ApiError(
      response.status,
      answer?.error ?? `the service answered ${response.status}; try again`,
      answer?.reasons ?? [],
    )
  }
  return answer as T
}
