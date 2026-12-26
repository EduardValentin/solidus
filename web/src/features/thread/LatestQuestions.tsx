import { ArrowRight } from 'lucide-react'

import { useThread } from '../../api/thread.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'
import { ListRow } from '../../ui/ListRow.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { RecordList } from '../../ui/RecordList.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Status } from '../../ui/Status.tsx'
import { followUps } from './QuestionGroup.tsx'
import { useWorkingReply } from './useWorkingReply.ts'

const LATEST = 3

export function LatestQuestions({ ticker }: { ticker: string }) {
  const history = useThread(ticker)
  useWorkingReply(ticker)
  const page = `/companies/${encodeURIComponent(ticker)}/questions`
  const groups = history.data?.pages[0].groups.slice(0, LATEST)

  return (
    <Panel
      title="Latest questions"
      inset="flush"
      actions={
        <ButtonLink to={page} variant="plain" trailing={ArrowRight}>
          All questions
        </ButtonLink>
      }
    >
      {history.isError && <Notice tone="concern">The questions could not be read: {history.error.message}</Notice>}
      {history.isPending && <Skeleton label="Loading questions" />}
      {groups?.length === 0 && <State kind="empty">No question yet.</State>}
      {!!groups?.length && (
        <RecordList bare>
          {groups.map((group) => (
            <ListRow
              key={group.question_id}
              title={group.question}
              to={`${page}#question-${group.question_id}`}
              trailing={<Status status={group.state} />}
              note={
                <p className="text-caption text-secondary">
                  {day(group.last_activity)}
                  {group.follow_ups > 0 && ` · ${followUps(group.follow_ups)}`}
                </p>
              }
            />
          ))}
        </RecordList>
      )}
    </Panel>
  )
}
