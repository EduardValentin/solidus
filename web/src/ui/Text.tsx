import { cx } from 'class-variance-authority'
import type { ComponentProps, HTMLAttributes } from 'react'
import { Link } from 'react-router'

const styles = {
  support: 'text-control text-secondary',
  note: 'text-caption font-normal text-secondary',
  quiet: 'text-caption font-normal text-quiet',
  strong: 'text-body font-strong',
  problem: 'whitespace-pre-line text-loss',
}

type Props = HTMLAttributes<HTMLElement> & { kind: keyof typeof styles; as?: 'span' | 'p' | 'div' | 'ul' }

export function Text({ kind, as: Tag = 'span', className, ...rest }: Props) {
  return <Tag className={cx(styles[kind], className)} {...rest} />
}

export function TextLink({ className, ...rest }: ComponentProps<typeof Link>) {
  return <Link className={cx('hit inline-flex max-w-full items-center rounded-control text-accent underline-offset-2 hover:underline', className)} {...rest} />
}
