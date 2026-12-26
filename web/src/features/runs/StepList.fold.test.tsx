import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { StepList } from './StepList.tsx'
import { runStep } from './testing.ts'

const step = (key: string, changes: Partial<Run['steps'][number]> = {}) =>
  runStep({ key, label: key, status: 'done', ...changes })

const DONE = ['peers.link', 'peers.load', 'refresh', 'summary', 'confirm', 'propose'].map((key) => step(key))
const names = (list: HTMLElement) => within(list).getAllByRole('listitem').map((item) => item.textContent)

describe('a long list of steps', () => {
  it('shows what failed first, then what works and waits, and folds what is done', async () => {
    render(
      <StepList
        steps={[...DONE, step('kpi_reader', { status: 'waiting' }), step('fix', { status: 'running' }), step('write.verdict', { status: 'failed', error: 'overloaded' })]}
        events={[]}
      />,
    )

    const open = screen.getByRole('list', { name: 'Steps' })
    expect(names(open)[0]).toContain('Write the verdict')
    expect(names(open)[1]).toContain('Fix the projection')
    expect(names(open)[2]).toContain('Read KPIs from documents')
    expect(names(open)).toHaveLength(3)

    const folded = screen.getByText('6 steps done').closest('details')!
    expect(folded).not.toHaveAttribute('open')
    await userEvent.click(screen.getByText('6 steps done'))
    expect(within(folded).getByText('Link the peers')).toBeVisible()
  })

  it('folds nothing of a short run', () => {
    render(<StepList steps={[step('refresh'), step('confirm')]} events={[]} />)

    expect(names(screen.getByRole('list', { name: 'Steps' }))).toHaveLength(2)
    expect(screen.queryByText(/steps done/)).toBeNull()
  })
})
