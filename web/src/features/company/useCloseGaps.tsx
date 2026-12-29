import { isActive, useActiveRuns, useLastRun, type Run } from '../../api/runs.ts'
import { useRunAsk } from '../runs/useRunAsk.tsx'
import { Button } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'
import { Text } from '../../ui/Text.tsx'

const KIND = 'close_gaps'

export function useCloseGaps(ticker: string, onStarted: (run: Run) => void) {
  const { data: active } = useActiveRuns(ticker)
  const { data: last } = useLastRun(ticker, KIND)
  const { ask, dialog } = useRunAsk(onStarted)
  const offered = active !== undefined && !active.some((run) => run.kind === KIND)

  return {
    history: last && !isActive(last) && (
      <div className="my-4 whitespace-pre-line">
        <Text kind="support" as="p">
        Closing was last tried on {day(last.finished_at ?? last.created_at)}:{' '}
        {last.result ?? last.error ?? last.status_label}
        </Text>
      </div>
    ),
    action: offered && (
      <Button
        variant="primary"
        onClick={() =>
          ask({
            title: 'Close gaps',
            sentence: `The agent checks the statements of ${ticker} and its peers. For gaps that remain, it can cite the annual report for an amount, an explicit zero or a line that is not separately disclosed. Unclear gaps stay open.`,
            kind: KIND,
            company: ticker,
            request: {},
          })
        }
      >
        Close gaps
      </Button>
    ),
    confirmation: dialog,
  }
}
