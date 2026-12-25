import { useEffect, useRef, useState } from 'react'

type Sent = { questionId: number; messageId: number }

/**
 * Moves focus to a message just sent, once the history holds it: to the question's summary for a new question,
 * else to the follow-up's heading.
 */
export function useArrival(shown: number[]) {
  const [sent, setSent] = useState<Sent>()
  const focused = useRef<Sent>(undefined)
  const present = sent !== undefined && shown.includes(sent.messageId)

  useEffect(() => {
    if (!present || focused.current === sent) return
    focused.current = sent
    const { questionId, messageId } = sent!
    const selector = questionId === messageId ? `#question-${questionId} summary` : `#message-${messageId}`
    document.querySelector<HTMLElement>(selector)?.focus()
  }, [sent, present])

  return (questionId: number, messageId: number) => setSent({ questionId, messageId })
}
