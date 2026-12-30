import { expect, it } from 'vitest'

import { followUpText, splitFollowUp } from './passage.ts'

it('keeps every paragraph of the selection separate from the question', () => {
  const quote = 'First line.\nNext line.\n\nAnother paragraph.'
  const question = 'What changed?\n\nWhy?'

  const text = followUpText(question, quote)

  expect(text).toBe('Quoted from the answer\n> First line.\n> Next line.\n> \n> Another paragraph.\n\nWhat changed?\n\nWhy?')
  expect(splitFollowUp(text)).toEqual({ quote, question })
})

it.each(['A question?\n\nMore detail.', '> 10% growth?\n\nIs that realistic?', '> 10%\nper year?\n\nWhy?'])(
  'keeps the original question intact for %s',
  (question) => {
    expect(splitFollowUp(followUpText(question))).toEqual({ question })
  },
)
