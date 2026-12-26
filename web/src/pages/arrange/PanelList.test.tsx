import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import { PanelList } from './PanelList.tsx'
import { layout } from './testing.ts'
import { useArrangementDraft } from './useArrangementDraft.ts'

function Arranging() {
  const draft = useArrangementDraft(layout())
  const [selected, setSelected] = useState(2)
  const [announced, announce] = useState('')
  return (
    <>
      <PanelList
        panels={draft.shown}
        selected={selected}
        onSelect={setSelected}
        onOpen={setSelected}
        onMove={draft.move}
        announce={announce}
      />
      <p role="status">{announced}</p>
    </>
  )
}

const button = (name: string) => screen.getByRole('button', { name })
const titles = () =>
  screen
    .getAllByRole('button', { name: /^Move .*(?<! up| down)$/ })
    .map((handle) => handle.getAttribute('aria-label')!.replace('Move ', ''))

describe('PanelList', () => {
  it('selects a row by its handle or its name', async () => {
    render(<Arranging />)
    expect(button('Move Free cash flow')).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(button('Move Returns'))

    expect(button('Move Returns')).toHaveAttribute('aria-pressed', 'true')
    expect(button('Move Free cash flow')).toHaveAttribute('aria-pressed', 'false')
    expect(titles()).toEqual(['Free cash flow', 'Revenue', 'Returns', 'Stores'])

    await userEvent.click(button('Stores'))
    expect(button('Move Stores')).toHaveAttribute('aria-pressed', 'true')
  })

  it('moves with the arrow keys on the handle and with the buttons', async () => {
    render(<Arranging />)

    button('Move Revenue').focus()
    await userEvent.keyboard('{ArrowDown}{ArrowDown}')
    expect(titles()).toEqual(['Free cash flow', 'Returns', 'Stores', 'Revenue'])
    await userEvent.keyboard('{ArrowUp}')
    expect(titles()).toEqual(['Free cash flow', 'Returns', 'Revenue', 'Stores'])

    await userEvent.click(button('Move Returns up'))
    expect(titles()).toEqual(['Returns', 'Free cash flow', 'Revenue', 'Stores'])
    await userEvent.click(button('Move Free cash flow down'))
    expect(titles()).toEqual(['Returns', 'Revenue', 'Free cash flow', 'Stores'])
    expect(button('Move Free cash flow')).toHaveAttribute('aria-pressed', 'true')
  })

  it('disables the moves beyond the ends', async () => {
    render(<Arranging />)
    expect(button('Move Free cash flow up')).toBeDisabled()
    expect(button('Move Free cash flow down')).toBeEnabled()
    expect(button('Move Stores down')).toBeDisabled()

    button('Move Free cash flow').focus()
    await userEvent.keyboard('{ArrowUp}')

    expect(titles()).toEqual(['Free cash flow', 'Revenue', 'Returns', 'Stores'])
    expect(screen.getByRole('status')).toBeEmptyDOMElement()
  })

  it('keeps the focus on what moved', async () => {
    render(<Arranging />)

    await userEvent.click(button('Move Returns up'))
    expect(button('Move Returns up')).toHaveFocus()
    await userEvent.click(button('Move Returns up'))
    expect(button('Move Returns')).toHaveFocus()
    await userEvent.keyboard('{ArrowDown}')
    expect(button('Move Returns')).toHaveFocus()
  })

  it('announces the position', async () => {
    render(<Arranging />)

    await userEvent.click(button('Move Returns up'))

    expect(screen.getByRole('status')).toHaveTextContent('Returns, position 2 of 4')
  })
})
