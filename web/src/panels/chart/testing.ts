export const marks = (drawing: Element, kind: 'bar' | 'point' | 'diamond') => [
  ...drawing.querySelectorAll(`[data-mark="${kind}"]`),
]

const texts = (drawing: Element, selector: string) =>
  [...drawing.querySelectorAll(selector)].map((each) => each.textContent)

export const markLabels = (drawing: Element) => texts(drawing, '[data-mark-label]')

export const periodTicks = (drawing: Element) => texts(drawing, '[data-period-tick]')
