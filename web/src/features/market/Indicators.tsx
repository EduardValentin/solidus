import { useRef, useState } from 'react'

import { useIndicators, type Indicator } from '../../api/market.ts'
import { Presets } from './Presets.tsx'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { Check } from '../../ui/Check.tsx'
import { ReadState } from '../../ui/ReadState.tsx'

export const keyOf = ({ address }: Indicator) => [address.source, address.name, address.period_type].join('/')
export const nameOf = ({ address, label, unit }: Indicator) =>
  [label, address.period_type === 'Q' ? 'Quarterly' : 'Annual', unit].filter(Boolean).join(' · ')

type Props = {
  ticker: string
  available: string[]
  averages: string[]
  selected: Indicator[]
  toggleAverage: (size: string) => void
  toggle: (item: Indicator) => void
  apply: (averages: string[], selected: Indicator[]) => void
  close: () => void
}

const income = new Set([
  'revenue', 'cost_of_revenue', 'gross_profit', 'operating_income', 'net_income', 'pretax_income',
  'diluted_shares', 'general_admin', 'income_tax_expense', 'interest_expense', 'nonoperating_income',
  'research_development', 'sales_marketing', 'selling_general_admin',
])
const cashFlow = new Set([
  'acquisitions', 'buybacks', 'capex', 'cfo', 'debt_issued', 'debt_repaid', 'depreciation_amortization',
  'dividends_paid', 'sbc',
])

const essentials = new Set([
  'revenue', 'operating_income', 'net_income', 'diluted_shares', 'eps', 'revenue_growth_pct', 'eps_growth_pct',
  'gross_margin_pct', 'operating_margin_pct', 'net_margin_pct', 'roic_pct', 'roe_pct', 'fcf', 'fcf_margin_pct',
  'fcf_per_share', 'cfo', 'capex', 'dividends_paid', 'buybacks', 'cash', 'long_term_debt', 'net_debt_to_ebitda',
])

function category({ address }: Indicator) {
  if (address.source === 'metric') return 'Financial metrics'
  if (income.has(address.name)) return 'Income statement'
  if (cashFlow.has(address.name)) return 'Cash flow'
  return 'Balance sheet'
}

export function Indicators({ ticker, available, averages, selected, toggleAverage, toggle, apply, close }: Props) {
  const read = useIndicators(ticker)
  const search = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const figures = (read.data ?? []).filter(({ address }) =>
    ['line_item', 'metric'].includes(address.source) && ['FY', 'Q'].includes(address.period_type))
  const byKey = new Map(figures.map((item) => [keyOf(item), item]))
  const matches = (label: string) => label.toLowerCase().includes(query.trim().toLowerCase())
  return (
    <Dialog open title="Indicators" onClose={close} initialFocus={search}>
      <Field
        label="Search indicators"
        type="search"
        ref={search}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <Disclosure title="Presets" className="mt-2">
        <Presets
          averages={averages}
          figures={selected.map(keyOf)}
          available={[...available, ...figures.map(keyOf)]}
          apply={(preset) => apply(preset.averages, preset.figures.flatMap((key) => byKey.get(key) ?? []))}
        />
      </Disclosure>
      {available.some((size) => matches(size + '-day moving average')) && (
        <Disclosure title="Moving averages" open>
          {available.map((size) => {
            const label = size + '-day moving average'
            return matches(label) && (
              <Check key={size} label={label} checked={averages.includes(size)} onChange={() => toggleAverage(size)} />
            )
          })}
        </Disclosure>
      )}
      <ReadState read={read} what="Fundamentals">
        {() => {
          const found = figures.filter((item) => query.trim()
            ? matches(nameOf(item)) || matches(category(item))
            : essentials.has(item.address.name) || selected.some((each) => keyOf(each) === keyOf(item)))
          return found.length ? (
            <>
              <p className="my-2 text-caption text-quiet">Long-term indicators · Search all figures. Values step at fiscal period end.</p>
              {['Income statement', 'Balance sheet', 'Cash flow', 'Financial metrics'].map((group) => {
                const items = found.filter((item) => category(item) === group)
                return items.length > 0 && (
                  <Disclosure key={group} title={group} open={!!query.trim()}>
                    {items.map((item) => (
                      <Check
                        key={keyOf(item)}
                        label={nameOf(item)}
                        checked={selected.some((each) => keyOf(each) === keyOf(item))}
                        onChange={() => toggle(item)}
                      />
                    ))}
                  </Disclosure>
                )
              })}
            </>
          ) : !available.some((size) => matches(size + '-day moving average')) && <p>No matching indicators.</p>
        }}
      </ReadState>
    </Dialog>
  )
}
