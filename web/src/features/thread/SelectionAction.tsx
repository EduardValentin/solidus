import { readers } from '../reading/selection.ts'
import { MessagesSquare, PenLine } from 'lucide-react'
import { createContext, useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react'

import { Button } from '../../ui/Button.tsx'

type Passage = { questionId: number; text: string }
export const QuoteAnswer = createContext<((passage: Passage) => void) | null>(null)

type Props = {
  list: RefObject<HTMLElement | null>
  docked?: boolean
  onAsk?: (passage: Passage) => void
}

function selectedAnswer(list: HTMLElement | null, research: boolean) {
  const selection = document.getSelection()
  if (!selection || selection.rangeCount !== 1 || selection.isCollapsed) return
  const range = selection.getRangeAt(0)
  const node = range.commonAncestorContainer
  const answer = (node instanceof Element ? node : node.parentElement)?.closest('[data-answer]')
  const reader = (node instanceof Element ? node : node.parentElement)?.closest('[data-reading]')
  const edit = reader && readers.get(reader)
  if (research === !!answer || !list?.contains(node)) return
  const question = answer?.closest<HTMLElement>('[data-question]')
  if (!question && !edit) return
  const text = selection.toString().trim()
  if (text) return { range, edit, passage: { questionId: Number(question?.dataset.question), text } }
}

export function SelectionAction({ list, docked, onAsk }: Props) {
  const research = !onAsk
  const button = useRef<HTMLDivElement>(null)
  const [active, setActive] = useState<ReturnType<typeof selectedAnswer>>()

  useEffect(() => {
    let touch = false
    let dragging = false
    let tapping = false
    const dismiss = () => {
      tapping = false
      setActive(undefined)
    }
    function start(event: PointerEvent) {
      if (button.current?.contains(event.target as Node)) return
      dismiss()
      if (!list.current?.contains(event.target as Node)) return
      touch = event.pointerType === 'touch'
      dragging = !touch
      if (!touch) return
      const selection = selectedAnswer(list.current, research)
      tapping = !!selection && Array.from(selection.range.getClientRects()).some((rect) =>
        event.clientX >= rect.left && event.clientX <= rect.right &&
        event.clientY >= rect.top && event.clientY <= rect.bottom)
    }
    function end(event: TouchEvent) {
      if (!tapping) return
      tapping = false
      const selection = selectedAnswer(list.current, research)
      if (!selection) return
      event.preventDefault()
      setActive(selection)
    }
    function changed() {
      setActive(touch || dragging ? undefined : selectedAnswer(list.current, research))
    }
    function finishDrag() {
      if (!dragging) return
      dragging = false
      changed()
    }
    function keyDown(event: KeyboardEvent) {
      if (event.shiftKey) touch = false
      if (event.key === 'Escape' && button.current) {
        event.preventDefault()
        event.stopPropagation()
        dismiss()
      }
    }

    document.addEventListener('pointerdown', start, true)
    document.addEventListener('pointerup', finishDrag)
    document.addEventListener('touchend', end, { passive: false })
    document.addEventListener('touchmove', dismiss)
    document.addEventListener('selectionchange', changed)
    document.addEventListener('keydown', keyDown, true)
    document.addEventListener('scroll', dismiss, true)
    window.addEventListener('resize', dismiss)
    return () => {
      document.removeEventListener('pointerdown', start, true)
      document.removeEventListener('pointerup', finishDrag)
      document.removeEventListener('touchend', end)
      document.removeEventListener('touchmove', dismiss)
      document.removeEventListener('selectionchange', changed)
      document.removeEventListener('keydown', keyDown, true)
      document.removeEventListener('scroll', dismiss, true)
      window.removeEventListener('resize', dismiss)
    }
  }, [list, research])

  useLayoutEffect(() => {
    const menu = button.current
    if (!active || !menu) return
    const rect = active.range.getBoundingClientRect()
    const bounds = list.current?.getBoundingClientRect()
    const gap = 8
    const left = Math.max(gap, bounds?.left ?? 0)
    const right = Math.min(window.innerWidth - gap, bounds?.right ?? window.innerWidth)
    const center = rect.left + (rect.width - menu.offsetWidth) / 2
    const below = rect.bottom + gap
    const above = rect.top - gap - menu.offsetHeight
    const limit = window.innerHeight - menu.offsetHeight - gap
    menu.style.left = Math.max(left, Math.min(center, right - menu.offsetWidth)) + 'px'
    menu.style.top = (below <= limit ? below : above >= gap ? above : limit) + 'px'
  }, [active, list])

  if (!active) return null
  return (
    <div ref={button} className="fixed z-50 flex w-max max-w-full flex-wrap rounded-control bg-raised text-ink shadow-floating">
      {onAsk && active.passage.questionId > 0 && (
      <Button
        size="compact"
        icon={MessagesSquare}
        onPointerDown={(event) => event.preventDefault()}
        onClick={() => {
          document.getSelection()?.removeAllRanges()
          setActive(undefined)
          onAsk(active.passage)
        }}
      >
        {docked ? 'Ask in side chat' : 'Ask about selection'}
      </Button>)}
      {active.edit && (onAsk ? ['Edit'] : ['Summarise', 'Elaborate', 'Edit']).map((action) => (
        <Button key={action} className={action === 'Edit' ? undefined : 'hidden medium:inline-flex'}
          variant={action === 'Edit' ? 'accent' : 'plain'} icon={!onAsk && action === 'Edit' ? PenLine : undefined}
          onPointerDown={(event) => event.preventDefault()} onClick={() => {
            active.edit?.(active.range, action)
            document.getSelection()?.removeAllRanges()
            setActive(undefined)
          }}>{action}</Button>
      ))}
    </div>
  )
}
