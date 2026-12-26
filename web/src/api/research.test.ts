import { waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { judgment, section } from '../features/research/testing.ts'
import { renderHookWithClient, serve } from '../testing.tsx'
import { useConfirmJudgment, useResearch } from './research.ts'

const latest = { period_end: '2026-05-31', annual_fiscal_year: 2026 }

describe('research', () => {
  it('reads the items in the order the service gives', async () => {
    const items = [section('verdict'), section('competitive_position'), judgment()]
    const fetched = serve(() => ({ latest, items, more: 0 }))

    const { result } = renderHookWithClient(() => useResearch('NKE'))

    await waitFor(() => expect(result.current.data?.items).toEqual(items))
    expect(result.current.data?.latest).toEqual(latest)
    expect(fetched.mock.calls[0]![0]).toBe('/api/companies/NKE/research?include_text=true&limit=100')
  })

  it('confirms a judgment and returns it', async () => {
    const confirmed = { item: 'judgment:panel:7', confirmed_at: '2026-12-26T12:00:00Z' }
    const fetched = serve(() => confirmed)
    const { result, client } = renderHookWithClient(() => useConfirmJudgment())
    const invalidated = vi.spyOn(client, 'invalidateQueries')

    await expect(result.current.mutateAsync({ ticker: 'NKE', target: 'panel:7' })).resolves.toEqual(confirmed)

    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/judgments/confirm',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ target: 'panel:7' }) }),
    )
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['research', 'NKE'] })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['quarter-update', 'NKE'] })
  })

  it('throws the reasons of a refusal', async () => {
    serve(() => Response.json({ error: 'not saved', reasons: ['panel:7 has no judgment; save one first'] }, { status: 422 }))
    const { result } = renderHookWithClient(() => useConfirmJudgment())

    await expect(result.current.mutateAsync({ ticker: 'NKE', target: 'panel:7' })).rejects.toMatchObject({
      reasons: ['panel:7 has no judgment; save one first'],
    })
  })
})
