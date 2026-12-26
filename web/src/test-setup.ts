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

// jsdom hides a popover and has no way to show it. Here Escape closes the last one opened, unless a dialog is over it.
if (typeof HTMLElement !== 'undefined' && !HTMLElement.prototype.showPopover) {
  const shown: { popover: HTMLElement; opener: Element | null }[] = []
  const tell = (popover: HTMLElement, type: string, newState: string) =>
    popover.dispatchEvent(Object.assign(new Event(type), { newState }))

  HTMLElement.prototype.showPopover = function () {
    tell(this, 'beforetoggle', 'open')
    shown.push({ popover: this, opener: document.activeElement })
    this.style.display = 'block'
    tell(this, 'toggle', 'open')
  }
  HTMLElement.prototype.hidePopover = function () {
    const place = shown.findIndex(({ popover }) => popover === this)
    if (place === -1) return
    const [{ opener }] = shown.splice(place, 1)
    tell(this, 'beforetoggle', 'closed')
    if (this.contains(document.activeElement) && opener instanceof HTMLElement) opener.focus()
    this.style.display = ''
    tell(this, 'toggle', 'closed')
  }
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element && event.target.closest('button[popovertarget]')
    const popover = button && document.getElementById(button.getAttribute('popovertarget')!)
    if (!popover) return
    if (shown.some((each) => each.popover === popover)) popover.hidePopover()
    else popover.showPopover()
  })
  document.addEventListener('keydown', (event) => {
    const last = shown.at(-1)?.popover
    if (event.key === 'Escape' && !event.defaultPrevented && !last?.querySelector('dialog[open]')) last?.hidePopover()
  })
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
