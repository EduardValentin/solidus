const quoteHeader = 'Quoted from the answer\n'

export function followUpText(draft: string, quote?: string) {
  return quote ? `${quoteHeader}> ${quote.replaceAll('\n', '\n> ')}\n\n${draft.trim()}` : draft
}

export function splitFollowUp(text: string) {
  const boundary = text.indexOf('\n\n')
  if (!text.startsWith(quoteHeader) || boundary < 0) return { question: text }
  const lines = text.slice(quoteHeader.length, boundary).split('\n')
  if (!lines.every((line) => line.startsWith('> '))) return { question: text }
  return { quote: lines.map((line) => line.slice(2)).join('\n'), question: text.slice(boundary + 2) }
}
