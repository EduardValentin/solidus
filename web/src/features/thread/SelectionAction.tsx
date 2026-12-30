import { MessagesSquare } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react'

import { Button } from '../../ui/Button.tsx'

type Passage = { questionId: number; text: string }
type Props = {
  list: RefObject<HTMLUListElement | null>
  docked?: boolean
  onAsk: (passage: Passage) => void
}

function selectedAnswer(list: HTMLUListElement | null) {
  const selection = document.getSelection()
  if (!selection || selection.rangeCount !== 1 || selection.isCollapsed) return
  const range = selection.getRangeAt(0)
  const node = range.commonAncestorContainer
  const answer = (node instanceof Element ? node : node.parentElement)?.closest('[data-answer]')
  const question = answer?.closest<HTMLElement>('[data-question]')
  if (!question || !list?.contains(question)) return
  const text = selection.toString().trim()
  if (text) return { range, passage: { questionId: Number(question.dataset.question), text } }
}

export function SelectionAction({ list, docked, onAsk }: Props) {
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
      const selection = selectedAnswer(list.current)
      tapping = !!selection && Array.from(selection.range.getClientRects()).some((rect) =>
        event.clientX >= rect.left && event.clientX <= rect.right &&
        event.clientY >= rect.top && event.clientY <= rect.bottom)
    }
    function end(event: TouchEvent) {
      if (!tapping) return
      tapping = false
      const selection = selectedAnswer(list.current)
      if (!selection) return
      event.preventDefault()
      setActive(selection)
    }
    function changed() {
      setActive(touch || dragging ? undefined : selectedAnswer(list.current))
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
  }, [list])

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
    <div ref={button} className="fixed z-50 w-max rounded-control text-ink shadow-floating">
      <Button
        icon={MessagesSquare}
        onPointerDown={(event) => event.preventDefault()}
        onClick={() => {
          document.getSelection()?.removeAllRanges()
          setActive(undefined)
          onAsk(active.passage)
        }}
      >
        {docked ? 'Ask in side chat' : 'Ask about selection'}
      </Button>
    </div>
  )
}
