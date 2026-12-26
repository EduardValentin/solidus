import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

const styles = {
  note: 'text-caption text-secondary',
  quiet: 'text-caption text-quiet',
  strong: 'text-body font-strong',
  problem: 'text-loss',
}

type Props = { kind: keyof typeof styles; as?: 'span' | 'p'; className?: string; children: ReactNode }

export function Text({ kind, as: Tag = 'span', className, children }: Props) {
  return <Tag className={cx(styles[kind], className)}>{children}</Tag>
}
