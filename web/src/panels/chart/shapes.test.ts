import { describe, expectTypeOf, it } from 'vitest'

import type { ShapeRecord } from './shapes.tsx'

type ToldOf<Anchor> = Parameters<Extract<ShapeRecord, { anchor: Anchor }>['marks']>[1]

describe('SHAPES', () => {
  it('tells only a column that the chart is stacked, as only its label follows a stack (checked by tsc)', () => {
    expectTypeOf<ToldOf<'column'>>().toHaveProperty('stacked')
    expectTypeOf<ToldOf<'point'>>().not.toHaveProperty('stacked')
  })
})
