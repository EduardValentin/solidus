/** A source a section names in brackets, read as far as it says which saved file it is. */
export type Citation = {
  text: string
  company: string
  /** Matches a saved document's path below its company folder. */
  file: RegExp | null
  unknownSections: string[]
  statement?: Statement
}

export const statements = {
  income: 'Income statement',
  balance: 'Balance sheet',
  cash_flow: 'Cash flow statement',
}

type Statement = keyof typeof statements

const statementNames: [RegExp, Statement][] = [
  [/^(?:consolidated )?(?:income statements?|statements? of (?:income|operations|earnings))$/, 'income'],
  [/^(?:consolidated )?balance sheets?$/, 'balance'],
  [/^(?:consolidated )?(?:cash flows?(?: statements?)?|statements? of cash flows?)$/, 'cash_flow'],
]

type Report = { company: string; years: string[] }

const SECTIONS: [RegExp, string][] = [
  [/^business$/, 'business'],
  [/^risk factors?$/, 'risk_factors'],
  [/^(management'?s? discussion( (and|&) analysis)?|md&a)$/, 'management_discussion'],
  [/^(quantitative and qualitative disclosures about )?market risk$/, 'market_risk'],
  [/^(notes?( \d+)?|(notes? (\d+ )?)?(to )?(the )?(consolidated )?financial statements)$/, 'notes'],
]

const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october',
  'november', 'december']

const ANNUAL = /^annual reports? (?:for )?((?:(?:fiscal(?: year)? |fy ?)?\d{4})(?:(?:,? and |, | & )(?:fiscal |fy ?)?\d{4})*)(.*)$/
const DATED: [RegExp, string][] = [
  [/^(?:results )?(?:press|earnings) release,? (?:of |dated )?(.+)$/, 'press-release'],
  [/^executive change(?: filing)?,? (?:of |dated )?(.+)$/, 'executive-change'],
  [/^proxy statement,? (?:of |dated )?(.+)$/, 'proxy-statement'],
]
const COMPANY = /^([A-Z][A-Z0-9.-]{0,9})(?:'s)? (?=[a-z])/i

function dateOf(words: string) {
  if (/^\d{4}-\d{2}-\d{2}$/.test(words)) return words
  const written = /^([a-z]+) (\d{1,2}), (\d{4})$/.exec(words)
  const month = written ? MONTHS.indexOf(written[1]!) + 1 : 0
  return month ? `${written![3]}-${String(month).padStart(2, '0')}-${written![2]!.padStart(2, '0')}` : null
}

function sectionsNamed(words: string) {
  const named = words
    .replace(/discussion and analysis/g, 'discussion & analysis')
    .replace(/quantitative and qualitative/g, 'quantitative & qualitative')
    .split(/,| and /)
    .map((each) => each.trim().replace(/^the /, ''))
    .filter(Boolean)
  const known: string[] = []
  const unknown: string[] = []
  let statement: Statement | undefined
  for (const name of named) {
    const plain = name.replace('quantitative & qualitative', 'quantitative and qualitative')
    const table = statementNames.find(([pattern]) => pattern.test(plain))
    if (table) {
      statement ??= table[1]
      continue
    }
    const section = SECTIONS.find(([pattern]) => pattern.test(plain))
    if (section) known.push(section[1])
    else unknown.push(name)
  }
  return { known, unknown, statement }
}

const annualFile = (years: string[], sections: string[]) =>
  new RegExp(`^annual-report-(${years.join('|')})/(${sections.join('|') || '[a-z_]+'})\\.md$`)

function datedFile(words: string) {
  for (const [pattern, prefix] of DATED) {
    const found = pattern.exec(words)
    if (!found) continue
    const date = dateOf(found[1]!)
    const year = prefix === 'proxy-statement' && /^\d{4}$/.test(found[1]!) ? `${found[1]}-\\d{2}-\\d{2}` : null
    const named = date ?? year
    return named ? new RegExp(`^${prefix}-${named}(-[\\w-]+)?\\.md$`) : null
  }
  return null
}

/** The parts of one bracket, split at semicolons, each a citation of its own. */
export function citationsIn(inside: string, ticker: string): Citation[] {
  let report: Report | null = null
  return inside.split(';').map((part) => {
    const text = part.trim()
    const plain = text.replace(/’/g, "'").replace(/\s+/g, ' ')
    const prefix = COMPANY.exec(plain)
    const symbol = prefix?.[1]
    const named = symbol && symbol === symbol.toUpperCase() ? symbol : null
    const words = plain.slice(named ? prefix![0].length : 0).toLowerCase()
    const citation: Citation = { text, company: named ?? ticker, file: datedFile(words), unknownSections: [] }

    const annual = ANNUAL.exec(words)
    if (annual) {
      report = { company: citation.company, years: annual[1]!.match(/\d{4}/g)! }
      const { known, unknown, statement } = sectionsNamed(annual[2]!)
      return { ...citation, statement, file: annualFile(report.years, known), unknownSections: unknown }
    }
    const { known, unknown, statement } = sectionsNamed(words)
    if (report && !named && (known.length || statement) && !unknown.length) {
      return { ...citation, statement, company: report.company, file: annualFile(report.years, known) }
    }
    report = null
    return citation
  })
}

export function documentsFor<T extends { path: string }>({ file }: Citation, documents: readonly T[]): T[] {
  return file ? documents.filter(({ path }) => file.test(path.slice(path.indexOf('/') + 1))) : []
}
