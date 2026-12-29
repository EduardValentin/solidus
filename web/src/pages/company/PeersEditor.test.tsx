import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { panel } from '../../panels/testing.ts'
import { job, layoutOf, openCompany } from './testing.tsx'

const peerLinks = (...peers: string[]) => ({
  table: 'peer_links',
  rows: peers.map((peer) => ({ ticker: 'NKE', peer })),
  row_count: peers.length,
  truncated: false,
})

const PEERS = '/companies/NKE#peers'
const COMPARISON = layoutOf([panel({ id: 2, title: 'Growth beside peers', tab: 'peers', basis: 'annual' })])
const DECK = { ticker: 'DECK', name: 'Deckers', loaded: false }

const editor = () => screen.findByRole('region', { name: 'Edit peers' })

async function addDeckers() {
  const user = userEvent.setup()
  await user.type(within(await editor()).getByRole('searchbox', { name: 'Find a peer' }), 'deck')
  await user.click(await screen.findByRole('button', { name: 'Add peer Deckers' }))
}

describe('PeersEditor', () => {
  it('adds a peer found by search', async () => {
    let linked = false
    const { fetched } = openCompany((method, url) => {
      if (url.includes('/companies/search')) return [DECK, { ticker: 'NKE', name: 'NIKE, Inc.', loaded: true }]
      if (url.includes('/tables/peer_links')) return peerLinks(...(linked ? ['DECK'] : []))
      if (method === 'PUT' && url.endsWith('/peers/DECK')) {
        linked = true
        return { ticker: 'NKE', peer: 'DECK', linked: true, job: null }
      }
    }, PEERS)

    await addDeckers()

    expect(await screen.findByRole('button', { name: 'Remove DECK' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/peers/DECK', expect.objectContaining({ method: 'PUT' }))
    expect(screen.queryByRole('button', { name: 'Add peer NIKE, Inc.' })).toBeNull()
    expect(screen.getByRole('searchbox', { name: 'Find a peer' })).toHaveFocus()
  })

  it('says why a match cannot be added', async () => {
    openCompany((_method, url) => {
      if (url.includes('/companies/search')) return [DECK, { ticker: 'NKE', name: 'NIKE, Inc.', loaded: true }]
      if (url.includes('/tables/peer_links')) return peerLinks('DECK')
    }, PEERS)
    await screen.findByRole('button', { name: 'Remove DECK' })

    await userEvent.type(within(await editor()).getByRole('searchbox', { name: 'Find a peer' }), 'deck')

    expect(await screen.findByText('Already a peer')).toBeVisible()
    expect(screen.getByText('This company')).toBeVisible()
    expect(screen.queryByRole('button', { name: /^Add peer/ })).toBeNull()
  })

  it('removes a peer', async () => {
    let linked = true
    const { fetched, asked } = openCompany((method, url) => {
      if (url.includes('/tables/peer_links')) return peerLinks(...(linked ? ['DECK'] : []))
      if (url.includes('/layout')) return COMPARISON
      if (method === 'DELETE') {
        linked = false
        return { ticker: 'NKE', peer: 'DECK', linked: false }
      }
    }, PEERS)
    const remove = await screen.findByRole('button', { name: 'Remove DECK' })
    await screen.findAllByRole('slider', { name: /FY2024 – FY2026/ })
    const before = asked('/panels/2/data').length

    await userEvent.click(remove)

    await vi.waitFor(() => expect(screen.queryByRole('button', { name: 'Remove DECK' })).toBeNull())
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/peers/DECK', expect.objectContaining({ method: 'DELETE' }))
    await vi.waitFor(() => expect(asked('/panels/2/data').length).toBeGreaterThan(before))
  })

  it("reads the panels and the explanations again when the peer's load ends", async () => {
    let state = job({ kind: 'load_company', company: 'DECK', status: 'running', progress: 'Collecting statements' })
    let linked = false
    const { client, asked } = openCompany((method, url) => {
      if (url.includes('/layout')) return COMPARISON
      if (url.includes('/companies/search')) return [DECK]
      if (url.includes('/tables/peer_links')) return peerLinks(...(linked ? ['DECK'] : []))
      if (method === 'PUT') {
        linked = true
        return { ticker: 'NKE', peer: 'DECK', linked: true, job: state }
      }
      if (url.includes('/jobs/7')) return state
    }, PEERS)
    await screen.findAllByRole('slider', { name: /FY2024 – FY2026/ })

    await addDeckers()
    expect(await within(await editor()).findByText('Collecting statements')).toBeInTheDocument()
    const before = asked('/panels/2/data').length
    const explained = ['explain', 'NKE', 'line_item', 'revenue', 'FY']
    client.setQueryData(explained, { peers: [{ company: 'DECK', missing: 'DECK is not loaded' }] })

    state = { ...state, status: 'done' }
    await act(() => client.refetchQueries({ queryKey: ['job', 7] }))

    await vi.waitFor(() => expect(asked('/panels/2/data').length).toBeGreaterThan(before))
    expect(client.getQueryState(explained)?.isInvalidated).toBe(true)
    expect(within(await editor()).queryByText('Collecting statements')).toBeNull()
  })
})
