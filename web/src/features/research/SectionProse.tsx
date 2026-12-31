import { createElement, Fragment, useMemo, type ReactNode } from 'react'
import Markdown, { type Components } from 'react-markdown'

import { Cite, Prose } from '../../ui/Prose.tsx'
import { citationsIn } from './citations.ts'
import { PanelReference } from './PanelReference.tsx'
import { SourceReader } from './SourceReader.tsx'

const PANEL_LINE = /^[ \t]*\[\[panel:(\d+)\]\][ \t]*$/m
const SOURCE = /(\[[^\]]*\])/
const ALLOWED = ['p', 'em', 'strong', 'ul', 'ol', 'li', 'blockquote']

/** A source named in brackets stands back from the sentence it supports, and opens what it names. */
const cited = (ticker: string, children: ReactNode): ReactNode =>
  [children].flat().map((child, place) =>
    typeof child === 'string'
      ? child
          .split(SOURCE)
          .map((part, index) =>
            index % 2 ? <Source key={`${place}-${index}`} ticker={ticker} bracketed={part} /> : part,
          )
      : child,
  )

function Source({ ticker, bracketed }: { ticker: string; bracketed: string }) {
  return (
    <Cite>
      [
      {citationsIn(bracketed.slice(1, -1), ticker).map((citation, place) => (
        <Fragment key={place}>
          {place > 0 && '; '}
          {citation.file ? <SourceReader citation={citation} /> : citation.text}
        </Fragment>
      ))}
      ]
    </Cite>
  )
}

function components(ticker: string): Components {
  const sourced = (tag: 'p' | 'li') =>
    function Sourced({ children }: { children?: ReactNode }) {
      return createElement(tag, null, cited(ticker, children))
    }
  return { p: sourced('p'), li: sourced('li') }
}

/** A section's text: a little markdown, and a panel wherever a line names one. */
export function SectionProse({ ticker, text }: { ticker: string; text: string }) {
  const rendered = useMemo(() => components(ticker), [ticker])
  // The split leaves prose at the even places and the ids of panels at the odd ones.
  return (
    <Prose>
      {text.split(PANEL_LINE).map((part, place) =>
        place % 2 ? (
          <PanelReference key={place} ticker={ticker} panelId={Number(part)} />
        ) : (
          <Markdown key={place} allowedElements={ALLOWED} components={rendered} unwrapDisallowed skipHtml>
            {part}
          </Markdown>
        ),
      )}
    </Prose>
  )
}
