import { useCallback, useId, useRef, useState, type FocusEvent, type FormEvent, type KeyboardEvent } from 'react'

import { isRefusal, useSetProjectionValue, type CaseName } from '../../api/projections.ts'
import { Button } from '../../ui/Button.tsx'
import { formatFigure, storedUnitWords } from '../../ui/format.ts'
import { TextField } from '../../ui/TextField.tsx'

type Props = {
  ticker: string
  case: CaseName
  node: string
  label: string
  unit: string
  fiscalYear: number
  /** The stored number, in the unit itself: the field holds it unscaled, so that an edit sends it exactly. */
  value: number
}

/** The room the label column takes, which stays in view over the other columns. */
const CLEAR_OF_LABELS = 'scroll-ml-[calc(var(--size-scroll-inset)+var(--space-24))]'

// A browser leaves a focused cell where it is when only the label column covers it.
const uncover = (event: FocusEvent) => event.currentTarget.scrollIntoView({ block: 'nearest', inline: 'nearest' })

const NOT_A_NUMBER = 'Enter a number.'

const failureWords = (error: Error) =>
  isRefusal(error) ? `This value is not allowed: ${error.reasons.join('; ')}` : 'This could not be saved. Try again.'

/** One assumption in one year: a button that opens into a field, saved with Enter and left with Escape. */
export function AssumptionCell({ ticker, case: shown, node, label, unit, fiscalYear, value }: Props) {
  const save = useSetProjectionValue(ticker)
  const [draft, setDraft] = useState<string | null>(null)
  const [unreadable, setUnreadable] = useState(false)
  const cell = useRef<HTMLDivElement>(null)
  const returnFocus = useRef(false)
  const id = useId()
  const name = `${label}, FY${fiscalYear}`

  const focusButton = useCallback((button: HTMLButtonElement | null) => {
    if (button && returnFocus.current) {
      returnFocus.current = false
      button.focus()
    }
  }, [])
  const focusField = useCallback((field: HTMLInputElement | null) => {
    field?.focus()
    field?.select()
  }, [])

  if (draft === null) {
    const shownValue = formatFigure(value, unit)
    return (
      <Button
        ref={focusButton}
        className={`justify-end ${CLEAR_OF_LABELS}`}
        aria-label={`${name}: ${shownValue}`}
        onFocus={uncover}
        onClick={() => setDraft(String(value))}
      >
        {shownValue}
      </Button>
    )
  }

  const clear = () => {
    setUnreadable(false)
    save.reset()
  }

  // Focus goes back to the button only while it is still in this cell, so a late answer does not pull it away.
  const close = () => {
    returnFocus.current = cell.current?.contains(document.activeElement) ?? false
    clear()
    setDraft(null)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (save.isPending) return
    const entry = draft.trim()
    const entered = Number(entry)
    if (entry === '' || !Number.isFinite(entered)) {
      save.reset()
      setUnreadable(true)
      return
    }
    if (entered === value) return close()
    setUnreadable(false)
    save.mutate({ case: shown, node, fiscal_year: fiscalYear, value: entered }, { onSuccess: close })
  }

  const cancel = (event: KeyboardEvent) => {
    if (event.key !== 'Escape' || save.isPending) return
    event.preventDefault()
    close()
  }

  const problem = unreadable ? NOT_A_NUMBER : save.error && failureWords(save.error)

  return (
    // Positioned, so that the hidden label stays inside the scrolling table and does not widen the page.
    <div ref={cell} className="relative ml-auto flex max-w-label-limit flex-col items-end gap-4 whitespace-normal">
      <form onSubmit={submit}>
        <TextField
          ref={focusField}
          label={name}
          hideLabel
          className={CLEAR_OF_LABELS}
          inputMode="decimal"
          size={12}
          value={draft}
          readOnly={save.isPending}
          aria-invalid={problem ? true : undefined}
          aria-describedby={problem ? `${id}-unit ${id}-problem` : `${id}-unit`}
          onChange={(event) => {
            setDraft(event.target.value)
            clear()
          }}
          onFocus={uncover}
          onKeyDown={cancel}
        />
      </form>
      <span id={`${id}-unit`} className="text-size-caption text-muted">
        {storedUnitWords(unit)}
      </span>
      <span role="status" className="text-size-caption text-muted">
        {save.isPending ? 'saving' : ''}
      </span>
      {save.error && <span className="text-size-caption text-muted">Stored: {value}</span>}
      {problem && (
        <span role="alert" id={`${id}-problem`} className="text-size-caption text-concern">
          {problem}
        </span>
      )}
    </div>
  )
}
