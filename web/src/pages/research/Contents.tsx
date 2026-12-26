import { TableOfContents } from 'lucide-react'
import { useState } from 'react'
import { useLocation } from 'react-router'

import type { SectionItem } from '../../api/research.ts'
import { sectionAnchor } from '../../features/research/anchors.ts'
import { sectionKey } from '../../features/research/sections.ts'
import { StateMark } from '../../features/research/StateMark.tsx'
import { Button } from '../../ui/Button.tsx'
import { NavList } from '../../ui/NavList.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Status } from '../../ui/Status.tsx'

type Props = { sections: SectionItem[]; current: SectionItem | undefined }

export function Contents({ sections, current, onChoose }: Props & { onChoose?: () => void }) {
  const { search } = useLocation()
  return (
    <NavList
      label="Report contents"
      current={current?.item}
      onChoose={onChoose}
      items={sections.map((section) => ({
        key: section.item,
        label: <EntryLabel section={section} />,
        to: { search, hash: `#${sectionAnchor(sectionKey(section))}` },
      }))}
    />
  )
}

/** A report's title, and beneath it what keeps it from being read as current. */
function EntryLabel({ section: { title, state, needs_renewal } }: { section: SectionItem }) {
  if (state === 'passed' && !needs_renewal) return title

  return (
    <span className="grid min-w-0 justify-items-start">
      <span>{title}</span>
      {state !== 'passed' && (
        <>
          {' '}
          <StateMark state={state} />
        </>
      )}
      {needs_renewal && (
        <>
          {' '}
          <Status status="needs_renewal" />
        </>
      )}
    </span>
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
