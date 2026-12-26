// @vitest-environment node
import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')
const tokens = read('./tokens.css')

it('defines one Tailwind theme with a single spacing scale and direct values', () => {
  expect(tokens).toMatch(/^@theme static \{[^{}]+\}\s*$/)
  expect(tokens).toContain('--color-*: initial')
  expect(tokens).toContain('--spacing: .25rem')
  expect(tokens).not.toMatch(/var\(|--spacing-\w/)
})

it('matches the token reference in the visual spec', () => {
  expect(read('../../../designs/visual-spec.md')).toContain(tokens.trim())
})

it('keeps the phone and wide hooks aligned with the layout breakpoints', () => {
  const hooks = read('./useIsPhone.ts')
  const medium = Number(/--breakpoint-medium: (\d+)px/.exec(tokens)![1])
  const wide = Number(/--breakpoint-wide: (\d+)px/.exec(tokens)![1])
  expect(hooks).toContain('(max-width: ' + (medium - 1) + 'px)')
  expect(hooks).toContain('(min-width: ' + wide + 'px)')
})
