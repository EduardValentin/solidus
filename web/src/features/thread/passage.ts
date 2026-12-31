const quoteHeader = 'Quoted from the answer\n'

export function followUpText(draft: string, quote?: string) {
  return quote ? `${quoteHeader}${quoted(quote)}\n\n${draft.trim()}` : draft
}

/** The figures a question is about, shown by their title and sent in words ahead of the question. */
export type Subject = { title: string; context: string }

export const SETTLEMENT_QUESTION = 'Help me settle these figures. What does the evidence support?'

const aboutHeader = 'About: '

const quoted = (text: string) => `> ${text.replaceAll('\n', '\n> ')}`
const unquoted = (lines: string[]) =>
  lines.every((line) => line.startsWith('> ')) ? lines.map((line) => line.slice(2)).join('\n') : undefined

export function aboutText(draft: string, subject?: Subject) {
  return subject ? `${aboutHeader}${subject.title}\n${quoted(subject.context)}\n\n${draft.trim()}` : draft
}

export function splitAbout(text: string): { question: string; about?: Subject } {
  const boundary = text.indexOf('\n\n')
  if (!text.startsWith(aboutHeader) || boundary < 0) return { question: text }
  const [title, ...lines] = text.slice(aboutHeader.length, boundary).split('\n')
  const context = unquoted(lines)
  if (!context) return { question: text }
  return { about: { title, context }, question: text.slice(boundary + 2) }
}

export function splitFollowUp(text: string) {
  const boundary = text.indexOf('\n\n')
  if (!text.startsWith(quoteHeader) || boundary < 0) return { question: text }
  const lines = text.slice(quoteHeader.length, boundary).split('\n')
  const quote = unquoted(lines)
  if (quote === undefined) return { question: text }
  return { quote, question: text.slice(boundary + 2) }
}
