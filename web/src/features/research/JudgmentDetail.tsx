import { ChartColumn, FileText, Table2 } from 'lucide-react'
import { InDialog } from '../../ui/Dialog.tsx'
import { SelectionAction } from '../thread/SelectionAction.tsx'
import { useContext, useRef } from 'react'

import { useConfirmJudgment, useFigureLabels, type JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Reading } from '../reading/Reading.tsx'
import { original } from '../reading/revisions.ts'
import { Status } from '../../ui/Status.tsx'
import { ExplainControl } from '../../explanations/ExplainControl.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { targetOf } from './anchors.ts'
import { JudgeAction } from './JudgeAction.tsx'
import { LEVEL_WORDS } from './levels.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { SourceReader } from './SourceReader.tsx'
import { sourceName } from './sourceName.ts'
import { Text } from '../../ui/Text.tsx'

const icons = { figure: ChartColumn, document: FileText, table: Table2 }
const SOURCE_KINDS = { figure: 'Figure', document: 'Document', table: 'Table' }

const NO_LABELS: ReadonlyMap<string, string> = new Map()

type Props = { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }

/** Why a judgment has its level: the reason, its sources, the period it rests on, and what can be asked for. */
export function JudgmentDetail({ ticker, judgment, onStarted }: Props) {
  const { title, level, text, sources = [], needs_renewal, rests_on } = judgment
  const target = targetOf(judgment.item)
  const inDialog = useContext(InDialog)
  const reason = useRef<HTMLDivElement>(null)
  const confirmation = useConfirmJudgment()
  const cited = sources.some((source) => source.kind === 'figure')
  const { data: labels = NO_LABELS } = useFigureLabels(ticker, cited)

  // The button is gone once the judgment holds again, so the reason takes the focus.
  const confirm = () =>
    !confirmation.isPending && confirmation.mutate({ ticker, target }, { onSuccess: () => reason.current?.focus() })

  return (
    <div className="grid min-w-0 gap-3">
      <div className="flex flex-wrap items-center gap-2">
        {level && (
          <div className="flex flex-wrap items-center gap-x-2 rounded-control bg-raised px-3 py-1">
            <Status status={level} />
            <ExplainControl label={LEVEL_WORDS[level]} target={{ kind: 'term', entryKind: 'judgment_level', key: level }} />
            {needs_renewal ? (
              <RenewalMark restsOn={rests_on} />
            ) : (
              rests_on && (
                <Text kind="quiet" as="p">
                  Rests on {rests_on}
                </Text>
              )
            )}
          </div>
        )}
        <JudgeAction ticker={ticker} target={target} title={title} exists onStarted={onStarted} />
      </div>
      <div ref={reason} tabIndex={-1} className="grid min-w-0 gap-3">
        {inDialog && <SelectionAction list={reason} />}
        {text && <Reading key={judgment.item} ticker={ticker} base={original(judgment.item, title, text)} />}
        {sources.length > 0 && (
          <div className="mt-2 border-t border-rule pt-4">
            <h4 className="mb-2 text-control font-semibold">Sources · {sources.length}</h4>
            <ul aria-label="Sources" className="divide-y divide-rule text-control text-secondary">
              {sources.map((source, place) => {
                const Icon = icons[source.kind]
                const text = sourceName(source, labels)
                const company = source.ref.split('/')[0]
                return (
                  <li className="flex gap-3 py-2 wrap-anywhere" key={place}>
                    <Icon aria-hidden size={16} className="mt-0.5 shrink-0 text-quiet" />
                    <div className="min-w-0">
                      <span className="sr-only">{SOURCE_KINDS[source.kind]}: </span>
                      {source.kind === 'document' && company && source.ref.includes('/') ? (
                        <SourceReader citation={{ company, text, file: null, unknownSections: [] }} path={source.ref} />
                      ) : (
                        <span className="font-medium text-ink">{text}</span>
                      )}
                      {source.note && <p className="mt-0.5 text-caption text-secondary"><span className="sr-only">, </span>{source.note}</p>}
                    </div>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
      </div>
      {needs_renewal && (
        <div>
          <Button pending={confirmation.isPending} onClick={confirm}>
            Confirm unchanged
          </Button>
        </div>
      )}
      <Refusal error={confirmation.error} />
    </div>
  )
}
