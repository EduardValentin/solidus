import Markdown from 'react-markdown'

import { Prose } from '../../ui/Prose.tsx'

const allowed = ['p', 'em', 'strong', 'ul', 'ol', 'li', 'blockquote', 'br', 'code', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']

export function AnalysisText({ text }: { text: string }) {
  return (
    <Prose compact>
      <Markdown
        allowedElements={allowed}
        components={{ h1: 'h4', h2: 'h4', h3: 'h4', h5: 'h4', h6: 'h4' }}
        unwrapDisallowed
        skipHtml
      >
        {text}
      </Markdown>
    </Prose>
  )
}
