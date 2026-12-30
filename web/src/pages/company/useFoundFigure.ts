import { useEffect, useMemo, useState } from 'react'
import { useLocation } from 'react-router'

import type { Panel, PanelLine, Tab } from '../../api/panels.ts'
import { keepInView } from '../../features/company/keepInView.ts'
import { setPeriod } from './usePeriodType.ts'

type Found = { line: PanelLine; inTable: boolean }

/**
 * Takes the page to a line that was found: its tab, in Annual if it has no quarters, its table at All data for
 * this visit, and the focus on its row or panel.
 */
export function useFoundFigure(
  panels: Panel[] | undefined,
  chooseTab: (tab: Tab, search?: string, panelId?: number) => void,
) {
  const { search } = useLocation()
  const [found, setFound] = useState<Found>()
  const [atAllData, setAtAllData] = useState<ReadonlySet<number>>(new Set())

  useEffect(() => (found ? reveal(found) : undefined), [found])

  const allData = useMemo(
    () => ({
      panels: atAllData,
      end: (panelId: number) => setAtAllData((ids) => new Set([...ids].filter((id) => id !== panelId))),
    }),
    [atAllData],
  )

  function choose(line: PanelLine) {
    const panel = panels?.find((panel) => panel.id === line.panel_id)
    const isTable = panel?.type === 'table'
    // A breakdown's member is a series keyed `breakdown/member`, with a row of its own at All data.
    const inTable = line.kind === 'row' || (line.kind === 'series' && (isTable || !!line.key?.includes('/')))
    if (inTable) setAtAllData((ids) => new Set(ids).add(line.panel_id))
    setFound({ line, inTable })

    const params = new URLSearchParams(search)
    if (line.annual_only && panel?.basis === 'switches') {
      setPeriod(params, line.panel_id, 'FY')
    }
    chooseTab(line.tab, params.size ? `?${params}` : '', line.tab === 'statements' ? line.panel_id : undefined)
  }

  return { choose, allData }
}

/** Shows the panel, then marks its row once the table has arrived. */
function reveal({ line, inTable }: Found) {
  let shown: HTMLElement | undefined
  let marked: HTMLElement | undefined
  let highlight: number | undefined

  const stop = keepInView(
    () => {
      const panel = document.getElementById(`panel-${line.panel_id}`)
      if (!panel || panel.closest('[hidden]')) return null
      return (inTable && rowOf(panel, line)) || panel
    },
    (element) => {
      const isRow = element.tagName === 'TR'
      if (element !== shown) {
        if (isRow) {
          marked = element
          element.dataset.found = ''
          highlight = window.setTimeout(() => {
            delete element.dataset.found
          }, 2500)
          element.tabIndex = -1
        }
        element.focus({ preventScroll: true })
        shown = element
      }
      element.scrollIntoView(isRow ? { block: 'center' } : undefined)
    },
  )

  return () => {
    stop()
    clearTimeout(highlight)
    delete marked?.dataset.found
    marked?.removeAttribute('tabindex')
  }
}

function rowOf(panel: HTMLElement, { row, label }: PanelLine) {
  const heading =
    row === null
      ? [...panel.querySelectorAll<HTMLElement>('tbody th[data-label]')].find((each) => each.dataset.label === label)
      : panel.querySelectorAll('tbody th[scope="row"]')[row]
  return heading?.closest('tr') ?? undefined
}
