import { useContext } from 'react'
import { Book } from '../reading/Notebook.tsx'
import { ArrowRight } from 'lucide-react'

import { useThread } from '../../api/thread.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { Status } from '../../ui/Status.tsx'
import { Text } from '../../ui/Text.tsx'
import { followUps } from './QuestionGroup.tsx'
import { useWorkingReply } from './useWorkingReply.ts'

const LATEST = 3

export function LatestQuestions({ ticker }: { ticker: string }) {
  const history = useThread(ticker)
  useWorkingReply(ticker)
  const page = `/companies/${encodeURIComponent(ticker)}/questions`
  const book = useContext(Book)
  const groups = history.data?.pages[0].groups.filter((group) => !book?.copies.get('archive:' + group.question_id)?.text).slice(0, LATEST)

  return (
    <Panel
      title={groups?.length ? "Latest questions" : "Questions"}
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
      {!!groups?.length && (
        <RecordList frame="bare">
          {groups.map((group) => (
            <ListRow
              key={group.question_id}
              title={book?.copies.get('title:' + group.question_id)?.text || group.question}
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
