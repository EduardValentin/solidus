export function tokens(count: number): string {
  return count.toLocaleString('en-US')
}

export function price(usd: number): string {
  return usd.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
}
