import { TableOfContents } from 'lucide-react'
import { useState } from 'react'
import { useLocation } from 'react-router'

import type { SectionItem } from '../../api/research.ts'
import { sectionAnchor } from '../../features/research/anchors.ts'
import { sectionKey } from '../../features/research/sections.ts'
import { Button } from '../../ui/Button.tsx'
import { ContentsList } from '../../ui/ContentsList.tsx'
import { Dialog } from '../../ui/Dialog.tsx'

type Props = { sections: SectionItem[]; current: SectionItem | undefined }

export function Contents({ sections, current, onChoose }: Props & { onChoose?: () => void }) {
  const { search } = useLocation()
  return (
    <ContentsList
      label="Report contents"
      current={current?.item}
      onChoose={onChoose}
      items={sections.map((section) => ({
        key: section.item,
        label: section.title,
        to: { search, hash: `#${sectionAnchor(sectionKey(section))}` },
      }))}
    />
  )
}

/** The contents behind a button, where there is no room for them beside the text. */
export function ContentsButton(props: Props) {
  const [open, setOpen] = useState(false)
  const [chose, setChose] = useState(false)

  return (
    <>
      <Button
        variant="plain"
        icon={TableOfContents}
        aria-haspopup="dialog"
        onClick={() => {
          setChose(false)
          setOpen(true)
        }}
      >
        Contents
      </Button>
      {/* A choice moves the focus to its report, so the sheet does not take it back. */}
      <Dialog open={open} title="Contents" onClose={() => setOpen(false)} finalFocus={() => !chose}>
        <Contents
          {...props}
          onChoose={() => {
            setChose(true)
            setOpen(false)
          }}
        />
      </Dialog>
    </>
  )
}
