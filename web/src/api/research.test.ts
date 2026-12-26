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

  it('names the period of an item that rests on a date by its fiscal quarter', async () => {
    const items = [
      section('call_trends', { rests_on: '2026-08-31' }),
      judgment('statement:cash_spent', { rests_on: '2026-02-28' }),
      section('business', { rests_on: 'FY2026' }),
    ]
    const points = [
      { fiscal_year: 2027, fiscal_quarter: 1, period_end: '2026-08-31', value: 1, status: 'resolved', text: '' },
    ]
    const fetched = serve((_method, url) => (url === '/api/figures/resolve' ? { points } : { latest, items, more: 0 }))

    const { result } = renderHookWithClient(() => useResearch('NKE'))

    await waitFor(() =>
      expect(result.current.data?.items.map((item) => item.rests_on)).toEqual([
        'FY2027 Q1',
        'quarter ended 28 Feb 2026',
        'FY2026',
      ]),
    )
    expect(fetched).toHaveBeenCalledWith(
      '/api/figures/resolve',
      expect.objectContaining({
        body: JSON.stringify({ company: 'NKE', source: 'line_item', name: 'revenue', period_type: 'Q' }),
      }),
    )
  })

  it('asks for no quarters when no item rests on a date', async () => {
    const fetched = serve(() => ({ latest, items: [section('business')], more: 0 }))

    const { result } = renderHookWithClient(() => useResearch('NKE'))

    await waitFor(() => expect(result.current.data).toBeDefined())
    expect(fetched).toHaveBeenCalledTimes(1)
  })

  it('leaves out an unwritten call older than the eight a research run writes, and keeps a written one', async () => {
    const quarters = ['2027Q1', '2026Q4', '2026Q3', '2026Q2', '2026Q1', '2025Q4', '2025Q3', '2025Q2', '2025Q1', '2024Q4']
    const calls = quarters.map((quarter) =>
      section(`calls/FY${quarter}`, quarter === '2024Q4' ? {} : { state: 'missing', rests_on: null }),
    )
    serve(() => ({ latest, items: [section('business'), ...calls], more: 0 }))

    const { result } = renderHookWithClient(() => useResearch('NKE'))

    await waitFor(() =>
      expect(result.current.data?.items.map((item) => item.item.replace('section:calls/FY', ''))).toEqual([
        'section:business',
        ...quarters.filter((quarter) => quarter !== '2025Q1'),
      ]),
    )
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
