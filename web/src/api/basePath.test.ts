import { afterEach, describe, expect, it } from 'vitest'

import { apiUrl, basePath } from './basePath.ts'

function serveUnder(href: string) {
  const base = document.createElement('base')
  base.href = href
  document.head.append(base)
}

describe('basePath', () => {
  afterEach(() => document.querySelector('base')?.remove())

  it('builds api addresses under the base path of the document', () => {
    serveUnder('/investing-research/')

    expect(basePath()).toBe('/investing-research')
    expect(apiUrl('/companies')).toBe('/investing-research/api/companies')
  })

  it('is empty at the root', () => {
    serveUnder('/')

    expect(basePath()).toBe('')
    expect(apiUrl('/companies')).toBe('/api/companies')
  })
})
