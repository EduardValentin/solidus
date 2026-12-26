import { ArrowRight } from 'lucide-react'

import { useThread } from '../../api/thread.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Status } from '../../ui/Status.tsx'
import { Text } from '../../ui/Text.tsx'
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
      {history.error && (
        <div className="inset-panel pb-3">
          <ReadFailure
            what="The questions"
            error={history.error}
            onRetry={history.refetch}
            retained={history.data !== undefined}
          />
        </div>
      )}
      {history.isPending && <Skeleton label="Loading questions" />}
      {groups?.length === 0 && <State kind="empty">No question yet.</State>}
      {!!groups?.length && (
        <RecordList frame="bare">
          {groups.map((group) => (
            <ListRow
              key={group.question_id}
              title={group.question}
              to={`${page}#question-${group.question_id}`}
              trailing={<Status status={group.state} />}
              note={
                <Text kind="note" as="p">
                  {day(group.last_activity)}
                  {group.follow_ups > 0 && ` · ${followUps(group.follow_ups)}`}
                </Text>
              }
            />
          ))}
        </RecordList>
      )}
    </Panel>
  )
}
