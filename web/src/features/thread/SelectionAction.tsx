import { TextQuote } from 'lucide-react'
import { useEffect, useState, type RefObject } from 'react'

import { Button } from '../../ui/Button.tsx'

type Passage = { questionId: number; text: string }

type Props = {
  list: RefObject<HTMLUListElement | null>
  docked?: boolean
  onAsk: (passage: Passage) => void
}

export function SelectionAction({ list, docked, onAsk }: Props) {
  const [passage, setPassage] = useState<Passage>()

  useEffect(() => {
    function readSelection() {
      const selection = document.getSelection()
      const range = selection?.rangeCount === 1 && !selection.isCollapsed ? selection.getRangeAt(0) : null
      const node = range?.commonAncestorContainer
      const answer = (node instanceof Element ? node : node?.parentElement)?.closest('[data-answer]')
      const question = answer?.closest<HTMLElement>('[data-question]')
      const text = question && list.current?.contains(question) ? selection?.toString().trim() : ''
      setPassage(text && question ? { questionId: Number(question.dataset.question), text } : undefined)
    }

    document.addEventListener('selectionchange', readSelection)
    return () => document.removeEventListener('selectionchange', readSelection)
  }, [list])

  if (!passage) return null
  return (
    <div className={docked ? 'flex justify-center pb-2' : 'fixed inset-x-0 bottom-5 z-10 mx-auto w-fit'}>
      <Button
        variant="primary"
        icon={TextQuote}
        onPointerDown={(event) => event.preventDefault()}
        onClick={() => {
          document.getSelection()?.removeAllRanges()
          setPassage(undefined)
          onAsk(passage)
        }}
      >
        Ask about selection
      </Button>
    </div>
  )
}
