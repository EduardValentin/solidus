import { Link } from 'react-router'

import { useThread } from '../../api/thread.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { day } from '../../ui/format.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { followUps } from './QuestionGroup.tsx'
import { ReplyBadge } from './ReplyBadge.tsx'
import { useWorkingReply } from './useWorkingReply.ts'

const LATEST = 3

export function LatestQuestions({ ticker }: { ticker: string }) {
  const history = useThread(ticker)
  useWorkingReply(ticker)
  const page = `/companies/${encodeURIComponent(ticker)}/questions`
  const groups = history.data?.pages[0].groups.slice(0, LATEST)

  return (
    <section aria-label="Latest questions" className={boxStyle}>
      <h2 className="mb-14">Latest questions</h2>
      {history.isError && (
        <Notice role="alert" tone="concern">
          The questions could not be read: {history.error.message}
        </Notice>
      )}
      {history.isPending && (
        <Notice>
          <Spinner label="Loading questions" />
        </Notice>
      )}
      {groups?.length === 0 && <Notice>No question yet.</Notice>}
      <ul>
        {groups?.map((group) => (
          <li
            key={group.question_id}
            className="flex flex-wrap items-center justify-between gap-8 border-t border-border py-8"
          >
            <span className="min-w-0 grow basis-row-label">
              <Link to={`${page}#question-${group.question_id}`} className={linkStyle}>
                {group.question}
              </Link>
              {group.follow_ups > 0 && (
                <span className="block text-size-note text-muted">{followUps(group.follow_ups)}</span>
              )}
              <span className="block text-size-note text-muted">{day(group.last_activity)}</span>
            </span>
            <ReplyBadge state={group.state} />
          </li>
        ))}
      </ul>
      <Link to={page} className={linkStyle}>
        All questions
      </Link>
    </section>
  )
}
