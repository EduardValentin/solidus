import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

import { forgetChartViews } from './panels/chart/chartViews.ts'

// jsdom lays nothing out, so it has nothing to scroll.
if (typeof Element !== 'undefined') Element.prototype.scrollIntoView ??= () => {}

// jsdom has no screen to ask about; a test about a phone answers for itself.
if (typeof window !== 'undefined') {
  // eslint-disable-next-line no-restricted-syntax -- jsdom needs a stub for the shared breakpoint hooks.
  window.matchMedia ??= () => Object.assign(new EventTarget(), { matches: false }) as MediaQueryList
}

afterEach(() => {
  cleanup()
  forgetChartViews()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})
