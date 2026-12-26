// @vitest-environment node
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

const rootBlock = (css: string) => /^:root \{\n[\s\S]*?^\}\n/m.exec(css)?.[0]

describe('tokens', () => {
  it('holds one root block and nothing else', () => {
    const tokens = read('./tokens.css')

    expect(tokens).toBe(rootBlock(tokens))
  })

  it('has every value the visual spec states', () => {
    const spec = read('../../../designs/visual-spec.md')
    const unstated = [...read('./tokens.css').matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)]
      .map(([, name, value]) => `\`${name}\` ${value}`)
      .filter((token) => !spec.includes(token))

    expect(unstated).toEqual([])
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
