import { describe, expect, it } from 'vitest'

import { citationsIn, documentsFor } from './citations.ts'

const listed = (...paths: string[]) => paths.map((path) => ({ path }))
const documents = listed(
  'NKE/annual-report-2024/business.md',
  'NKE/annual-report-2025/business.md',
  'NKE/annual-report-2025/management_discussion.md',
  'NKE/annual-report-2025/notes.md',
  'NKE/annual-report-2025/risk_factors.md',
  'NKE/press-release-2026-02-26.md',
  'NKE/proxy-statement-2026-04-14.md',
  'NKE/executive-change-2025-03-03.md',
)

function found(inside: string) {
  return citationsIn(inside, 'NKE').map((citation) => ({
    company: citation.company,
    paths: documentsFor(citation, documents).map(({ path }) => path.slice(4)),
    unknown: citation.unknownSections,
  }))
}

describe('citationsIn', () => {
  it.each([
    ['annual report 2025, business', ['annual-report-2025/business.md']],
    ['Annual report fiscal 2025, risk factors', ['annual-report-2025/risk_factors.md']],
    ['annual report 2025, management’s discussion and analysis', ['annual-report-2025/management_discussion.md']],
    ['annual report FY2025, note 7', ['annual-report-2025/notes.md']],
    ['annual report 2025, business and risk factors', ['annual-report-2025/business.md', 'annual-report-2025/risk_factors.md']],
    ['annual reports 2024 and 2025, business', ['annual-report-2024/business.md', 'annual-report-2025/business.md']],
    ['press release 2026-02-26', ['press-release-2026-02-26.md']],
    ['results press release, February 26, 2026', ['press-release-2026-02-26.md']],
    ['proxy statement 2026', ['proxy-statement-2026-04-14.md']],
    ['executive change filing, 2025-03-03', ['executive-change-2025-03-03.md']],
  ])('finds the saved text of %s', (inside, paths) => {
    expect(found(inside)).toEqual([{ company: 'NKE', paths, unknown: [] }])
  })

  it('reads each part of a compound reference, a bare section keeping the report before it', () => {
    expect(found('annual report 2025, business; risk factors; press release 2026-02-26')).toEqual([
      { company: 'NKE', paths: ['annual-report-2025/business.md'], unknown: [] },
      { company: 'NKE', paths: ['annual-report-2025/risk_factors.md'], unknown: [] },
      { company: 'NKE', paths: ['press-release-2026-02-26.md'], unknown: [] },
    ])
  })

  it('offers every section of the year when none it has is named', () => {
    const all = documents.map(({ path }) => path.slice(4)).filter((path) => path.startsWith('annual-report-2025/'))
    expect(found('annual report 2025')[0]!.paths).toEqual(all)
    expect(found('annual report 2025, competition')[0]).toEqual({ company: 'NKE', paths: all, unknown: ['competition'] })
  })

  it('reads the filing of the company the citation names by its ticker', () => {
    expect(citationsIn('DECK annual report 2025, business', 'NKE')[0]!.company).toBe('DECK')
  })

  it.each([
    'annual report 2019, business',
    'press release FY2026 Q1',
    'Deckers annual report 2025, business',
    'Reuters, Nike resets, 2026',
  ])('matches nothing for %s', (inside) => {
    expect(found(inside)[0]!.paths).toEqual([])
  })
})
