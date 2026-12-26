import { describe, expect, it } from 'vitest'

import { alongLine, labelStep, overlap, placeLabels, type WantedLabel } from './placeLabels.ts'

const plot = { left: 0, right: 300, top: 0, bottom: 200 }

type Named = WantedLabel & { name: string }
const wanted = (name: string, changes: Partial<WantedLabel> = {}): Named => ({
  name,
  text: '46.4',
  x: 100,
  centres: [90, 110],
  clearOf: [],
  latest: false,
  ...changes,
})
const placed = (...labels: Named[]) =>
  Object.fromEntries(placeLabels(labels, plot).map(({ name, box }) => [name, (box.top + box.bottom) / 2]))

describe('placeLabels', () => {
  it('takes the first place that is free, and leaves a label out when none is', () => {
    expect(placed(wanted('a'), wanted('b'), wanted('c'))).toEqual({ a: 90, b: 110 })
  })

  it('places the latest first and always', () => {
    const latest = { latest: true }
    const all = placed(wanted('a'), wanted('x', latest), wanted('y', latest), wanted('z', latest))

    expect(all).toMatchObject({ x: 90, y: 110 })
    expect(Object.keys(all).sort()).toEqual(['x', 'y', 'z'])
    expect(Math.min(Math.abs(all.z - 90), Math.abs(all.z - 110))).toBeGreaterThanOrEqual(16)
  })

  it('leaves out a latest label that has no place of its own', () => {
    expect(placed(wanted('a', { latest: true, centres: [] }))).toEqual({})
  })

  it('keeps clear of marks and inside the plot', () => {
    expect(placed(wanted('a', { clearOf: [{ left: 90, right: 110, top: 85, bottom: 95 }] }))).toEqual({ a: 110 })
    expect(placed(wanted('a', { centres: [2, 20] }))).toEqual({ a: 20 })
    expect(placeLabels([wanted('a', { x: 299 })], plot)[0].box.right).toBe(300)
  })
})

describe('a line between marks', () => {
  const line = alongLine({ x: 60, y: 70 }, { x: 140, y: 100 })

  it('is kept clear of: the label goes to the next place free of it', () => {
    expect(placed(wanted('a', { clearOf: line }))).toEqual({ a: 110 })
  })

  it('leaves the place beside the mark when above and below are crossed', () => {
    const [{ box }] = placeLabels(
      [wanted('a', { asideOf: 100, clearOf: [{ left: 99, right: 101, top: 60, bottom: 140 }] })],
      plot,
    )

    expect((box.left + box.right) / 2).not.toBe(100)
    expect((box.top + box.bottom) / 2).toBe(100)
  })
})

describe('latest labels that meet at one point', () => {
  const point = { left: 95, right: 105, top: 95, bottom: 105 }
  const line = [{ left: 99, right: 101, top: 0, bottom: 200 }]
  const latest = { latest: true, asideOf: 100, centres: [85, 115], clearOf: [point, ...line] }

  it('stay beside their point, clear of its own mark', () => {
    const [first, second] = placeLabels([wanted('a', latest), wanted('b', latest)], plot)

    expect(first.box.right).toBeLessThanOrEqual(point.left)
    expect(Math.abs((second.box.top + second.box.bottom) / 2 - 100)).toBeLessThanOrEqual(16)
  })
})

describe('latest labels of several lines', () => {
  const linesBelow = [{ left: 220, right: 290, top: 106, bottom: 160 }]
  const at = (name: string, mark: number) =>
    wanted(name, { latest: true, x: 285, asideOf: mark, centres: [mark - 15, mark + 15], clearOf: linesBelow })

  it('stay in the order of their marks, and near them, even over a line', () => {
    const all = placed(at('higher', 100), at('lower', 104))

    expect(all.higher).toBeLessThan(all.lower)
    expect(Math.abs(all.lower - 104)).toBeLessThanOrEqual(32)
  })
})

describe('latest labels of lines that nearly meet at the bottom of the plot', () => {
  const at = (name: string, mark: number) =>
    wanted(name, { latest: true, x: 285, asideOf: mark, centres: [mark - 15, mark + 15] })

  it('form one column in the order of their marks, moved up to fit', () => {
    const labels = placeLabels([at('a', 188), at('b', 189), at('c', 190), at('d', 191)], plot)
    const tops = Object.fromEntries(labels.map(({ name, box }) => [name, box.top]))

    expect(labels).toHaveLength(4)
    expect(['a', 'b', 'c', 'd'].toSorted((one, other) => tops[one]! - tops[other]!)).toEqual(['a', 'b', 'c', 'd'])
    for (const { box } of labels) expect(box.bottom).toBeLessThanOrEqual(plot.bottom)
    for (const [index, { box }] of labels.entries()) {
      for (const other of labels.slice(index + 1)) expect(overlap(box, other.box)).toBe(false)
    }
  })
})

describe('labelStep', () => {
  it('skips labels until neighbouring values have room', () => {
    expect(labelStep(['46.4', '9.9'], 60)).toBe(1)
    expect(labelStep(['46.4', '9.9'], 24)).toBe(2)
    expect(labelStep(['46.4%'], 15)).toBe(3)
    expect(labelStep(['46.4%'], 14)).toBe(4)
  })
})
