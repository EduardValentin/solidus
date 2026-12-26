import { Route, Routes } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'

import { renderWithRouter, serve } from '../testing.tsx'
import { Shell } from './Shell.tsx'
import SystemPage from './SystemPage.tsx'

const modules = import.meta.glob<Record<string, unknown>>(['../ui/**/*.tsx', '!../ui/**/*.test.tsx'], { eager: true })

afterEach(() => vi.restoreAllMocks())

it('renders every public UI component in the gallery or its shell', () => {
  const components = Object.values(modules).flatMap((module) =>
    Object.keys(module)
      .filter((name) => /^[A-Z]/.test(name) && typeof module[name] === 'function')
      .map((name) => ({ name, spy: vi.spyOn(module as Record<string, () => unknown>, name) })),
  )
  expect(components.map(({ name }) => name)).toContain('ChartFrame')
  serve(() => ({ runs: [], more: 0 }))
  vi.stubGlobal('ResizeObserver', class {
    observe() {}
    unobserve() {}
    disconnect() {}
  })
  for (const at of ['/system', '/system?view=company', '/system?view=reading']) {
    renderWithRouter(
      <Routes>
        <Route element={<Shell />}>
          <Route path="/system" element={<SystemPage />} />
        </Route>
      </Routes>,
      { at },
    ).unmount()
  }
  expect(components.filter(({ spy }) => !spy.mock.calls.length).map(({ name }) => name)).toEqual([])
})
