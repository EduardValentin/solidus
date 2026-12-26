import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

import { forgetChartViews } from './panels/chart/chartViews.ts'

// jsdom has the dialog element and none of its methods.
if (typeof HTMLDialogElement !== 'undefined') {
  const openers = new WeakMap<HTMLDialogElement, Element | null>()
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    openers.set(this, document.activeElement)
    this.open = true
  }
  // A browser gives the focus back to what had it when the dialog was opened.
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
    this.open = false
    const opener = openers.get(this)
    if (opener instanceof HTMLElement) opener.focus()
    this.dispatchEvent(new Event('close'))
  }
}

// jsdom lays nothing out, so it has nothing to scroll.
if (typeof Element !== 'undefined') Element.prototype.scrollIntoView ??= () => {}

// jsdom has no screen to ask about; a test about a phone answers for itself.
if (typeof window !== 'undefined') {
  window.matchMedia ??= () => Object.assign(new EventTarget(), { matches: false }) as MediaQueryList
}

afterEach(() => {
  cleanup()
  forgetChartViews()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})
