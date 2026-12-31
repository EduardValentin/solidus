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
      <Text kind="note" as="p" className="mt-3">
        Last attempt · {day(last.finished_at ?? last.created_at)} · {last.status_label}
      </Text>
    ),
    action: offered && (
      <Button
        variant="primary"
        onClick={() =>
          ask({
            title: 'Close gaps',
            sentence: `Check ${ticker} and peer filings. Unverified gaps stay open.`,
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
