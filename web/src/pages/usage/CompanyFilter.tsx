import { useSearchParams } from 'react-router'

import { useCompanies } from '../../api/companies.ts'
import { Select } from '../../ui/Field.tsx'

export function useChosenCompany() {
  const [params, setParams] = useSearchParams()
  const company = params.get('company')?.toUpperCase() || null
  const choose = (ticker: string) => setParams(ticker ? { company: ticker } : {})
  return [company, choose] as const
}

export function CompanyFilter() {
  const [chosen, choose] = useChosenCompany()
  const tickers = useCompanies().data?.map((company) => company.ticker) ?? []
  if (chosen && !tickers.includes(chosen)) tickers.push(chosen)

  return (
    <Select label="Company" hideLabel value={chosen ?? ''} onChange={(event) => choose(event.target.value)}>
      <option value="">All companies</option>
      {tickers.map((ticker) => (
        <option key={ticker} value={ticker}>
          {ticker}
        </option>
      ))}
    </Select>
  )
}
