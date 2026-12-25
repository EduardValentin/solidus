export const alreadyExists = (name: string) => `A template named ${name} exists. Nothing was created.`

export function returned(companies: string[], standard: string) {
  if (companies.length === 0) return 'No company follows it.'
  return `${companies.join(', ')} ${companies.length === 1 ? 'returns' : 'return'} to ${standard}.`
}
