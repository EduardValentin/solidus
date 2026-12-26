import { createElement, type ReactNode } from 'react'
import Markdown, { type Components } from 'react-markdown'

import { Cite, Prose } from '../../ui/Prose.tsx'
import { PanelReference } from './PanelReference.tsx'

const PANEL_LINE = /^[ \t]*\[\[panel:(\d+)\]\][ \t]*$/m
const SOURCE = /(\[[^\]]*\])/
const ALLOWED = ['p', 'em', 'strong', 'ul', 'ol', 'li', 'blockquote']

/** A source named in brackets stands back from the sentence it supports. */
const muted = (children: ReactNode): ReactNode =>
  [children].flat().map((child, place) =>
    typeof child === 'string'
      ? child
          .split(SOURCE)
          .map((part, index) => (index % 2 ? <Cite key={`${place}-${index}`}>{part}</Cite> : part))
      : child,
  )

const withMutedSources = (tag: 'p' | 'li') =>
  function Sourced({ children }: { children?: ReactNode }) {
    return createElement(tag, null, muted(children))
  }

const COMPONENTS: Components = { p: withMutedSources('p'), li: withMutedSources('li') }

/** A section's text: a little markdown, and a panel wherever a line names one. */
export function SectionProse({ ticker, text }: { ticker: string; text: string }) {
  // The split leaves prose at the even places and the ids of panels at the odd ones.
  return (
    <Prose>
      {text.split(PANEL_LINE).map((part, place) =>
        place % 2 ? (
          <PanelReference key={place} ticker={ticker} panelId={Number(part)} />
        ) : (
          <Markdown key={place} allowedElements={ALLOWED} components={COMPONENTS} unwrapDisallowed skipHtml>
            {part}
          </Markdown>
        ),
      )}
    </Prose>
  )
}
