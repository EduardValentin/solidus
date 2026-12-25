import type { Message, QuestionGroup, ReplyState, Thread } from '../../api/thread.ts'

export function message(id: number, text: string, state: ReplyState = 'done', answer: string | null = `Answer ${id}`): Message {
  return {
    id,
    text,
    sent_at: `2026-11-${String(id).padStart(2, '0')}T12:00:00+00:00`,
    reply: { run_id: 100 + id, state, text: answer, error: null, started_runs: [] },
  }
}

export function group(...messages: Message[]): QuestionGroup {
  const [question] = messages
  const newest = messages[messages.length - 1]
  return {
    question_id: question.id,
    question: question.text,
    last_activity: newest.sent_at,
    follow_ups: messages.length - 1,
    state: newest.reply.state,
    can_follow_up: messages.some((each) => each.reply.state === 'done' || each.reply.state === 'budget_reached'),
    messages,
  }
}

export function thread(groups: QuestionGroup[], changes: Partial<Thread> = {}): Thread {
  return { company: 'NKE', working: null, groups, more: 0, ...changes }
}
