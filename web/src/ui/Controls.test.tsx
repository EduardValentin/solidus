import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'

import { Button, ButtonLink, IconButton } from './Button.tsx'
import { Check } from './Check.tsx'
import { FilterBar } from './FilterBar.tsx'
import { Field, Select } from './Field.tsx'
import { SegmentedControl } from './SegmentedControl.tsx'

it('keeps focus and blocks a second submission while pending', async () => {
  const click = vi.fn()
  const { rerender } = render(<Button onClick={click}>Save</Button>)
  const button = screen.getByRole('button', { name: 'Save' })
  await userEvent.click(button)
  rerender(
    <Button onClick={click} pending>
      Save
    </Button>,
  )
  await userEvent.keyboard('{Enter}')
  expect(button).toHaveFocus()
  expect(button).toHaveAttribute('aria-busy', 'true')
  expect(click).toHaveBeenCalledOnce()
})

it('preserves links and announces icon toggles', async () => {
  const click = vi.fn()
  render(
    <MemoryRouter>
      <ButtonLink to="/runs">Runs</ButtonLink>
      <IconButton icon={Plus} label="Add peer" pressed onClick={click} />
    </MemoryRouter>,
  )
  expect(screen.getByRole('link', { name: 'Runs' })).toHaveAttribute('href', '/runs')
  await userEvent.click(screen.getByRole('button', { name: 'Add peer', pressed: true }))
  expect(click).toHaveBeenCalledOnce()
})

it('associates units and errors, retains line breaks and supports native selects', async () => {
  render(
    <>
      <Field type="number" label="Budget" unit="USD" error="Above limit" />
      <Field type="textarea" label="Notes" />
      <Select label="From">
        <option>2025</option>
        <option>2026</option>
      </Select>
    </>,
  )
  const budget = screen.getByRole('spinbutton', { name: 'Budget' })
  expect(budget).toHaveAccessibleDescription('Above limit USD')
  expect(budget).toBeInvalid()
  const notes = screen.getByRole('textbox', { name: 'Notes' })
  await userEvent.type(notes, 'One{Enter}Two')
  expect(notes).toHaveValue('One\nTwo')
  const select = screen.getByRole('combobox', { name: 'From' })
  await userEvent.selectOptions(select, '2026')
  expect(select).toHaveValue('2026')
})

it('labels the mixed checkbox and supports native keyboard selection', async () => {
  function Example() {
    const [value, setValue] = useState('annual')
    return (
      <>
        <Check label="All" mixed />
        <SegmentedControl
          label="Period"
          value={value}
          onChange={setValue}
          options={[
            { value: 'annual', label: 'Annual' },
            { value: 'other', label: 'Other', disabled: true },
            { value: 'quarterly', label: 'Quarterly' },
          ]}
        />
      </>
    )
  }
  render(<Example />)
  const check = screen.getByRole('checkbox', { name: 'All' })
  expect(check).toBePartiallyChecked()
  await userEvent.click(screen.getByText('All'))
  expect(check).toBeChecked()
  const options = within(screen.getByRole('group', { name: 'Period' }))
  await userEvent.click(options.getByLabelText('Annual'))
  await userEvent.keyboard('{ArrowRight}')
  expect(options.getByLabelText('Quarterly')).toBeChecked()
})

it('keeps an unavailable action focusable, explains it and blocks submission', async () => {
  const click = vi.fn()
  const submit = vi.fn((event) => event.preventDefault())
  render(
    <form onSubmit={submit}>
      <Button unavailable="A run is working" type="submit" onClick={click}>
        Start
      </Button>
    </form>,
  )
  const button = screen.getByRole('button', { name: 'Start' })
  await userEvent.tab()
  expect(button).toHaveFocus()
  expect(button).toHaveAccessibleDescription('A run is working')
  await userEvent.keyboard('{Enter}')
  await userEvent.click(button)
  expect(click).not.toHaveBeenCalled()
  expect(submit).not.toHaveBeenCalled()
})

it('makes the reason for an unavailable plain action visible by default', () => {
  const action = (hideReason?: boolean) => (
    <Button variant="plain" unavailable="Finish the current run first" hideReason={hideReason}>Start</Button>
  )
  const { rerender } = render(action())
  const button = screen.getByRole('button', { name: 'Start' })
  expect(button).toHaveAccessibleDescription('Finish the current run first')
  expect(screen.getByText('Finish the current run first')).toBeVisible()
  rerender(action(true))
  expect(screen.getByText('Finish the current run first')).not.toBeVisible()
  expect(button).toHaveAccessibleDescription('Finish the current run first')
})

it('keeps an icon action unavailable through a pending request and explains a refusal', async () => {
  const click = vi.fn()
  const props = { onClick: click, icon: Plus, label: 'Add' }
  const { rerender } = render(<IconButton {...props} pending />)
  const button = screen.getByRole('button', { name: 'Add' })
  await userEvent.click(button)
  expect(button).toHaveAttribute('aria-busy', 'true')
  rerender(<IconButton {...props} unavailable="Already included" />)
  expect(button).toHaveAccessibleDescription('Already included')
  await userEvent.click(button)
  expect(click).not.toHaveBeenCalled()
})

it('applies the phone filter draft once with Enter and returns to the filter button', async () => {
  vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: true }))
  const change = vi.fn()
  render(
    <FilterBar
      title="Filters"
      value={{ least: '4' }}
      reset={{ least: '' }}
      onChange={change}
      fields={({ value, onChange }) => (
        <Field label="Minimum" value={value.least} onChange={(event) => onChange({ least: event.target.value })} />
      )}
    >
      Search
    </FilterBar>,
  )
  const button = screen.getByRole('button', { name: 'Filters, filtered' })
  await userEvent.click(button)
  await userEvent.type(screen.getByRole('textbox'), '5{Enter}')
  expect(change).toHaveBeenCalledExactlyOnceWith({ least: '45' })
  expect(button).toHaveFocus()
})
