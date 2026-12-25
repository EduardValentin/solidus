import { unitWords, withMinusSign } from '../../ui/format.ts'

const SCALED_UNITS = ['USD', 'shares', 'USD per share']

/** A value's text with its unit in words, for the units the text itself does not show. */
export function withUnit(text: string, unit: string): string {
  const signed = withMinusSign(text)
  return SCALED_UNITS.includes(unit) ? `${signed} ${unitWords(unit)}` : signed
}
