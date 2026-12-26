export function periodLabel(fiscalYear: number, fiscalQuarter: number | null, periodType: string): string {
  if (fiscalQuarter === null) return `FY${fiscalYear}`
  const quarter = `FY${fiscalYear} Q${fiscalQuarter}`
  return periodType === 'TTM' ? `${quarter}, trailing twelve months` : quarter
}
