/** Brings a panel under the bar of tabs and moves the focus to it. */
export function showPanel(id: number) {
  const panel = document.getElementById(`panel-${id}`)
  panel?.focus({ preventScroll: true })
  panel?.scrollIntoView()
}
