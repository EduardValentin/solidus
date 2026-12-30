import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { useRun, type Run } from '../../api/runs.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { RunActions } from './RunActions.tsx'
import { run } from './testing.ts'

const kinds = { kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }

function Actions() {
  const { data } = useRun(7)
  return data ? <RunActions run={data} /> : null
}

function show(shown: Run, answer: (url: string) => unknown = () => shown) {
  let held = shown
  const fetched = serve((method, url) => {
    if (url.endsWith('/run-kinds')) return kinds
    if (method === 'GET') return held
    const answered = answer(url)
    if (!(answered instanceof Response)) held = answered as Run
    return answered
  })
  const { container, client } = renderWithClient(<Actions />)
  const posted = () =>
    fetched.mock.calls
      .filter(([, init]) => init?.method === 'POST')
      .map(([url, init]) => [url, init?.body && JSON.parse(init.body as string)])
  return { container, posted, client }
}

const button = (name: string) => screen.findByRole('button', { name })

describe('RunActions', () => {
  it('cancels a working run', async () => {
    const { posted } = show(run(), () => run({ cancel_requested: true }))

    await userEvent.click(await button('Stop run'))

    const stopping = await button('Stopping')
    expect(stopping).toHaveAttribute('aria-disabled', 'true')
    expect(stopping).toHaveFocus()
    await userEvent.click(stopping)
    expect(posted()).toEqual([['/api/runs/7/cancel', undefined]])
  })

  it.each(['company', 'projection'])('refreshes the saved thread when a failed %s reply continues', async (scope) => {
    const reply = run({ kind: 'single_agent', request: { agent: `${scope}-assistant` }, status: 'failed' })
    const { client } = show(reply, () => ({ ...reply, status: 'queued' }))
    const key = ['thread', 'NKE', scope, '']
    client.setQueryData(key, {})

    await userEvent.click(await button('Continue run'))

    await vi.waitFor(() => expect(client.getQueryState(key)?.isInvalidated).toBe(true))
  })

  it('offers continue on a failed run', async () => {
    const { posted } = show(run({ status: 'failed', estimated_usd: 0.4 }), () => run({ status: 'queued' }))

    await userEvent.click(await button('Continue run'))

    expect(await button('Stop run')).toBeVisible()
    expect(posted()).toEqual([['/api/runs/7/continue', {}]])
  })

  it.each([
    ['budget_reached', 3],
    ['failed', 3.2],
  ] as const)('asks for a further amount before continuing a run at its budget, %s', async (status, spent) => {
    const { posted } = show(run({ status, estimated_usd: spent }), () => run({ status: 'queued' }))

    await userEvent.click(await button('Continue run'))
    const further = screen.getByRole('spinbutton', { name: 'Further budget, in estimated dollars' })
    await vi.waitFor(() => expect(further).toHaveValue(3))
    expect(posted()).toEqual([])
    await userEvent.clear(further)
    await userEvent.type(further, '2{Enter}')

    expect(await button('Stop run')).toBeVisible()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(posted()).toEqual([['/api/runs/7/continue', { budget_usd: 2 }]])
  })

  it('offers no more than the limit still allows', async () => {
    show(run({ status: 'budget_reached', budget_usd: 49, estimated_usd: 49 }))

    await userEvent.click(await button('Continue run'))

    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(1))
  })

  it('shows a refusal with its reasons', async () => {
    show(run({ status: 'failed' }), () =>
      Response.json({ error: 'the run cannot be continued', reasons: ['the worker is stopped'] }, { status: 422 }),
    )

    await userEvent.click(await button('Continue run'))

    const refusal = await screen.findByRole('alert')
    expect(refusal).toHaveTextContent('the run cannot be continued')
    expect(refusal).toHaveTextContent('the worker is stopped')
  })

  it('offers nothing on a finished run', async () => {
    const { container } = show(run({ status: 'completed' }))

    await vi.waitFor(() => expect(fetch).toHaveBeenCalled())
    expect(screen.queryByRole('button')).toBeNull()
    expect(container).toBeEmptyDOMElement()
  })
})
