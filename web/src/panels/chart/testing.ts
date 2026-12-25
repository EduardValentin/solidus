export const marks = (drawing: Element, kind: 'bar' | 'point' | 'diamond') => [
  ...drawing.querySelectorAll(`[data-mark="${kind}"]`),
]

const texts = (drawing: Element, selector: string) =>
  [...drawing.querySelectorAll(selector)].map((each) => each.textContent)

export const markLabels = (drawing: Element) => texts(drawing, '[data-mark-label]')

export const periodTicks = (drawing: Element) => texts(drawing, '[data-period-tick]')

/** The sides that have a value axis with numbers. */
export const valueAxes = (drawing: Element) =>
  [...drawing.querySelectorAll('.recharts-yAxis-tick-labels')].map((axis) =>
    axis.querySelector('text')?.getAttribute('orientation'),
  )
