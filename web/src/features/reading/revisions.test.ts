import { describe, expect, it } from 'vitest'

import { current, excerpt, integrate, latest, original, paragraphs, refusal, replace, tableRows, whole } from './revisions.ts'

const base = original('section:business', 'Business', 'Sales rose.\n\nCosts grew.\n\nMargins fell.')

describe('personal reading copies', () => {
  it.each([[0, 2], [2, 0]])('moves paragraph %i into %i without moving the middle paragraph', (source, target) => {
    const all = paragraphs(base)
    const [copy] = integrate(all[source], all[target], 'Combined.', false)
    expect(paragraphs(copy).map(excerpt)).toEqual(source === 0 ? ['Costs grew.', 'Combined.'] : ['Combined.', 'Costs grew.'])
    expect(copy.original).toBe(base.text)
  })

  it('keeps the answer when promoting it into a research paragraph', () => {
    const answer = original('answer:company:1:1', 'Growth?', 'New stores opened.')
    const changes = integrate(whole(answer), paragraphs(base)[0], 'Sales rose as new stores opened.', true)
    expect(changes).toHaveLength(1)
    expect(changes[0].text).toContain('opened.\n\nCosts grew.')
  })

  it('keeps later takeaways attached and opens any revised takeaway', () => {
    const copy = { ...base, folds: paragraphs(base).map(({ start, end }) => ({ start, end, label: 'Detail' })) }
    const changed = replace(paragraphs(copy)[0], 'Sales increased.')
    expect(changed.folds.map(({ start, end }) => changed.text.slice(start, end))).toEqual(['Costs grew.', 'Margins fell.'])
  })

  it('retains the newest edit until the underlying source changes', () => {
    const first = replace(whole(base), 'First')
    const last = replace(whole(first), 'Last')
    const edits = latest([first, last].map((copy) => ({ action: 'Summarise', copies: [copy] })))
    const refreshed = original(base.key, base.title, 'Renewed')
    expect(current(edits, base)).toBe(last)
    expect(current(edits, refreshed)).toBe(refreshed)
  })
})

describe('fact checks', () => {
  it.each(['$3 million', '$2 billion', '€2 million', '2 million', '-$2 million', '$2 million in May 2028'])(
    'blocks a changed figure or period such as %s', (value) => {
      expect(refusal('Simplify', 'Profit was $2 million.', 'Profit was ' + value + '.')).toBeTruthy()
    })
  it.each(['It grew.', 'It did not grow. [Report]', 'It grew. [Other]', 'It grew. [[panel:1]]'])(
    'blocks changes to qualifications or citations in %s', (result) => {
      expect(refusal('Simplify', 'It grew. [Report]', result)).toBeTruthy()
    })
  it('permits a shorter sentence with unchanged evidence', () => {
    expect(refusal('Summarise', 'Revenue was reported at $2 million. [Report]', 'Revenue was $2 million. [Report]')).toBeUndefined()
  })
  it('keeps missing values empty in a comparison', () => {
    expect(tableRows('| Year | Sales |\n| --- | --- |\n| FY2026 | |')).toEqual([['Year', 'Sales'], ['FY2026', '']])
  })
})

it('rejects swapping the two years of a comparison', () => {
  expect(refusal('Summarise', 'FY2025 $1. FY2026 $2.', 'FY2025 $2. FY2026 $1.')).toBeTruthy()
})

it.each([
  ['Elaborate', 'FY2025 $1. FY2026 $2.', 'FY2025 $2. FY2026 $1.'],
  ['Simplify', '$1, $2, $1', '$1, $2, $2'],
  ['Consolidate conversation', 'Growth [A]. Costs [B].', 'Growth [B]. Costs [A].'],
])('preserves ordered evidence during %s', (action, evidence, result) => {
  expect(refusal(action, evidence, result)).toBeTruthy()
})

it('keeps the folded source accessible when a destination is renewed', () => {
  const answer = original('answer:company:1:1', 'Growth?', 'New stores opened.')
  const copies = integrate(whole(answer), paragraphs(base)[0], 'Sales rose as new stores opened.', false)
  const book = latest([{ action: 'Fold into', copies }])
  const renewed = original(base.key, base.title, 'Renewed')
  expect(current(book, renewed)).toBe(renewed)
  expect(current(book, answer)).toMatchObject({
    text: answer.text,
    folds: [{ start: 0, end: answer.text.length, destination: base.key }],
  })
})
