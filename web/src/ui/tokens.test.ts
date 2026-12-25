// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

const rootBlock = (css: string) => /^:root \{\n[\s\S]*?^\}\n/m.exec(css)?.[0]

describe('tokens', () => {
  it('holds the root block of the mockups and nothing else', () => {
    expect(read('./tokens.css')).toBe(rootBlock(read('../../../designs/mockups/mockups.css')))
  })

  it('gives the Tailwind scales no value of their own', () => {
    const theme = /@theme[^{]*\{([\s\S]*?)\n\}/.exec(read('./index.css'))?.[1] ?? ''
    const own = theme
      .split(';')
      .map((line) => line.trim())
      .filter((line) => /^--(color|spacing|text|radius)-/.test(line))
      .filter((line) => !/: (var\(--[\w-]+\)|initial|0px|transparent|currentColor)$/.test(line))

    expect(theme).toContain('--color-*: initial')
    expect(own).toEqual([])
  })
})
