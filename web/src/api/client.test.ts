import { describe, expect, it, vi } from 'vitest'

import { ApiError, request } from './client.ts'

function answering(status: number, body: string) {
  const fetched = vi.fn(async () => new Response(body, { status }))
  vi.stubGlobal('fetch', fetched)
  return fetched
}

describe('request', () => {
  it('sends the body as JSON to the api and reads the answer', async () => {
    const fetched = answering(200, '{"favourite": true}')

    await expect(request('PUT', '/companies/NKE/favourite', { favourite: true })).resolves.toEqual({
      favourite: true,
    })
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/favourite', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: '{"favourite":true}',
    })
  })

  it('throws the refusal with its status and reasons', async () => {
    answering(422, '{"error": "XYZ files no US GAAP annual report", "reasons": ["no 10-K"]}')

    await expect(request('POST', '/companies/XYZ/load')).rejects.toEqual(
      new ApiError(422, 'XYZ files no US GAAP annual report', ['no 10-K']),
    )
  })

  it('says what to do when the failed answer is not the service speaking', async () => {
    answering(502, '<html>Bad gateway</html>')

    await expect(request('GET', '/companies')).rejects.toEqual(
      new ApiError(502, 'the service answered 502; try again', []),
    )
  })

  it('returns a successful answer that reports an error of its own, as a failed job does', async () => {
    answering(200, '{"status": "failed", "error": "refused"}')

    await expect(request('GET', '/jobs/1')).resolves.toEqual({ status: 'failed', error: 'refused' })
  })
})
