import { createElement, type ReactNode } from 'react'
import Markdown, { type Components } from 'react-markdown'

import { PanelReference } from './PanelReference.tsx'

const PANEL_LINE = /^[ \t]*\[\[panel:(\d+)\]\][ \t]*$/m
const SOURCE = /(\[[^\]]*\])/
const SPACED =
  '[&>p]:my-18 [&_ul]:my-18 [&_ul]:list-disc [&_ul]:pl-20 [&_ol]:my-18 [&_ol]:list-decimal [&_ol]:pl-20 [&_blockquote]:my-18 [&_blockquote]:border-l [&_blockquote]:border-edge [&_blockquote]:pl-20'
const ALLOWED = ['p', 'em', 'strong', 'ul', 'ol', 'li', 'blockquote']

/** A source named in brackets stands back from the sentence it supports. */
const muted = (children: ReactNode): ReactNode =>
  [children].flat().map((child, place) =>
    typeof child === 'string'
      ? child.split(SOURCE).map((part, index) =>
          index % 2 ? (
            <span key={`${place}-${index}`} className="text-muted">
              {part}
            </span>
          ) : (
            part
          ),
        )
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
    <div className={`max-w-[65ch] text-size-heading leading-reading ${SPACED}`}>
      {text.split(PANEL_LINE).map((part, place) =>
        place % 2 ? (
          <div key={place} className="text-size-body leading-body">
            <PanelReference ticker={ticker} panelId={Number(part)} />
          </div>
        ) : (
          <Markdown key={place} allowedElements={ALLOWED} components={COMPONENTS} unwrapDisallowed skipHtml>
            {part}
          </Markdown>
        ),
      )}
    </div>
  )
}
