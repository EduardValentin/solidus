import { MemoryRouter, Route, Routes, useLocation } from 'react-router'

import { renderWithClient, serve } from '../../testing.tsx'
import { ArrangePage } from './ArrangePage.tsx'
import { layout } from './testing.ts'

type Answer = (method: string, url: string, body?: string) => unknown

/** The arrange page over a mocked api; `answer` wins over the usual answers when it returns something. */
export function openArrange(answer: Answer = () => undefined, path = '/companies/NKE/arrange?period=quarterly') {
  const fetched = serve((method, url, body) => {
    const own = answer(method, url, body)
    if (own !== undefined) return own
    if (method === 'DELETE') return { removed: true }
    return layout()
  })
  const rendered = renderWithClient(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/companies/:ticker/arrange" element={<ArrangePage />} />
        <Route path="/companies/:ticker" element={<Company />} />
      </Routes>
    </MemoryRouter>,
  )
  const writes = () =>
    fetched.mock.calls
      .filter(([, init]) => init?.method && init.method !== 'GET')
      .map(([url, init]) => [init!.method, url.replace(/^.*\/api/, ''), init!.body && JSON.parse(String(init!.body))])
  return { ...rendered, writes }
}

function Company() {
  const { search, hash, state } = useLocation()
  return (
    <output data-testid="company">
      {search}
      {hash} {JSON.stringify(state)}
    </output>
  )
}
