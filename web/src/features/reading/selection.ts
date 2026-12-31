import type { Copy } from '../../api/notebook.ts'
import { protectedTokens, type Passage } from './revisions.ts'

export const readers = new WeakMap<Element, (range: Range, action: string) => void>()

function boundary(node: Node, offset: number, copy: Copy) {
  const block = (node instanceof Element ? node : node.parentElement)?.closest<HTMLElement>('[data-offset]')
  if (!block) return
  const start = Number(block.dataset.offset)
  const before = document.createRange()
  before.selectNodeContents(block)
  before.setEnd(node, offset)
  const visible = before.toString().replace(/\s/g, '')
  let cursor = start
  for (const letter of visible) {
    while (cursor < copy.text.length && copy.text[cursor] !== letter && /[\s*_`#>|+-]/.test(copy.text[cursor])) cursor++
    if (!copy.text.startsWith(letter, cursor)) return
    cursor += letter.length
  }
  return cursor
}

export function locate(copy: Copy, range: Range): Passage | undefined {
  let start = boundary(range.startContainer, range.startOffset, copy)
  const end = boundary(range.endContainer, range.endOffset, copy)
  if (start === undefined || end === undefined) return
  const selected = range.toString().trim()
  if (!selected) return
  while (start < end && copy.text[start] !== selected[0] && /[\s*_`#>|+-]/.test(copy.text[start])) start++
  let finish = end
  const raw = copy.text.slice(start, end)
  const plain = (value: string) => value.replace(/[\s*_`#>|+-]/g, '')
  if (!raw || plain(raw) !== plain(selected)) return
  for (const token of ['**', '__', '*', '_', '`']) {
    if (copy.text.slice(start - token.length, start) === token && raw.includes(token)) {
      start -= token.length
      break
    }
  }
  for (const token of ['**', '__', '*', '_', '`']) {
    if (copy.text.startsWith(token, end) && raw.includes(token)) {
      finish += token.length
      break
    }
  }
  for (const match of protectedTokens(copy.text)) {
    const inside = (position: number) => match.index < position && position < match.index + match[0].length
    if (inside(start) || inside(finish)) return
  }
  return { copy, start, end: finish }
}
