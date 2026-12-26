import { useCallback, useId, useRef, useState, type FocusEvent, type FormEvent, type KeyboardEvent } from 'react'

import { isRefusal, useSetProjectionValue, type CaseName } from '../../api/projections.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { formatFigure, storedUnitWords } from '../../ui/format.ts'
import { useIsPhone } from '../../ui/useIsPhone.ts'
import { Text } from '../../ui/Text.tsx'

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

// A browser leaves a focused cell where it is when only the label column covers it.
const uncover = (event: FocusEvent) => event.currentTarget.scrollIntoView({ block: 'nearest', inline: 'nearest' })

const NOT_A_NUMBER = 'Enter a number.'

const failureWords = (error: Error) =>
  isRefusal(error) ? `This value is not allowed: ${error.reasons.join('; ')}` : 'This could not be saved. Try again.'

/**
 * One assumption in one year: a button that opens into a field, in place or in a sheet on a phone, saved with Enter
 * and left with Escape.
 */
export function AssumptionCell({ ticker, case: shown, node, label, unit, fiscalYear, value }: Props) {
  const save = useSetProjectionValue(ticker)
  const phone = useIsPhone()
  const [draft, setDraft] = useState<string | null>(null)
  const [unreadable, setUnreadable] = useState(false)
  const cell = useRef<HTMLDivElement>(null)
  const field = useRef<HTMLInputElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const returnFocus = useRef(false)
  const id = useId()
  const name = `${label}, FY${fiscalYear}`

  const focusButton = useCallback((button: HTMLButtonElement | null) => {
    trigger.current = button
    if (button && returnFocus.current) {
      returnFocus.current = false
      button.focus()
    }
  }, [])
  const focusField = useCallback((input: HTMLInputElement | null) => {
    field.current = input
    input?.focus()
    input?.select()
  }, [])

  const shownValue = formatFigure(value, unit)
  // The button's padding hangs outside the column's edge, so its figure ends where the read-only ones do; sized to
  // its content, a narrow column cannot squeeze it and push the figure off that edge.
  const button = (
    <span className="-mr-3 inline-block w-max">
      <Button
        ref={focusButton}
        variant="plain"
        aria-label={`${name}: ${shownValue}`}
        onFocus={uncover}
        onClick={() => setDraft(String(value))}
      >
        {shownValue}
      </Button>
    </span>
  )
  if (draft === null && !phone) return button

  const clear = () => {
    setUnreadable(false)
    save.reset()
  }

  // Focus goes back to the button only while it is still in this cell, so a late answer does not pull it away.
  const close = () => {
    // The sheet gives the focus back itself.
    returnFocus.current = !phone && (cell.current?.contains(document.activeElement) ?? false)
    clear()
    setDraft(null)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (save.isPending) return
    const entry = draft!.trim()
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

  const problem = unreadable ? NOT_A_NUMBER : (save.error && failureWords(save.error)) || undefined
  const form = `${id}-form`

  const editor = (
    <div ref={cell} className="grid justify-items-end gap-1 text-left whitespace-normal">
      <form id={form} onSubmit={submit} className={phone ? 'w-full' : 'w-32'}>
        <Field
          ref={focusField}
          label={name}
          hideLabel={!phone}
          unit={storedUnitWords(unit)}
          error={problem}
          inputMode="decimal"
          value={draft ?? ''}
          readOnly={save.isPending}
          onChange={(event) => {
            setDraft(event.target.value)
            clear()
          }}
          onFocus={uncover}
          onKeyDown={cancel}
        />
      </form>
      <span role="status">
        <Text kind="note">{save.isPending ? 'saving' : ''}</Text>
      </span>
      {save.error && <Text kind="note">Stored: {value}</Text>}
    </div>
  )
  if (!phone) return editor

  return (
    <>
      {button}
      <Dialog
        open={draft !== null}
        title={`${shown[0].toUpperCase()}${shown.slice(1)} case, FY${fiscalYear}`}
        onClose={() => !save.isPending && close()}
        initialFocus={field}
        finalFocus={trigger}
        footer={
          <>
            <Button variant="plain" onClick={close} unavailable={save.isPending}>
              Cancel
            </Button>
            <Button type="submit" form={form} variant="primary" pending={save.isPending}>
              Save
            </Button>
          </>
        }
      >
        {draft !== null && editor}
      </Dialog>
    </>
  )
}
