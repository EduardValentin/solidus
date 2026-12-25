import { describe, expect, it, vi } from 'vitest'

import { ApiError } from './client.ts'
import { createQueryClient } from './queryClient.ts'

async function reads(error: Error) {
  const read = vi.fn(async () => {
    throw error
  })
  await createQueryClient()
    .fetchQuery({ queryKey: ['read'], queryFn: read })
    .catch(() => {})
  return read.mock.calls.length
}

describe('createQueryClient', () => {
  it.each([400, 404, 422])('does not ask again after a %i', async (status) => {
    expect(await reads(new ApiError(status, 'refused', []))).toBe(1)
  })

  it.each([new ApiError(500, 'down', []), new TypeError('no network')])(
    'asks once more, quickly, after %s',
    async (error) => {
      const started = Date.now()

      expect(await reads(error)).toBe(2)
      expect(Date.now() - started).toBeLessThan(900)
    },
  )
})
