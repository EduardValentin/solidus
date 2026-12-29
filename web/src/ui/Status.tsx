import { cx } from 'class-variance-authority'
import {
  ArrowDown,
  ArrowUp,
  ArrowUpRight,
  Ban,
  Circle,
  CircleCheck,
  CircleDashed,
  CircleX,
  Clock,
  Equal,
  LoaderCircle,
  OctagonAlert,
  RefreshCw,
  TriangleAlert,
  type LucideIcon,
} from 'lucide-react'
import type { ReactNode } from 'react'

const tones = {
  neutral: 'text-quiet',
  accent: 'text-accent',
  gain: 'text-gain',
  warn: 'text-warn',
  loss: 'text-loss',
}

export const statuses = {
  fine: ['Fine', CircleCheck, 'gain'],
  passed: ['Passed', CircleCheck, 'gain'],
  done: ['Done', CircleCheck, 'gain'],
  on_track: ['On track', CircleCheck, 'gain'],
  resolved: ['Resolved', CircleCheck, 'gain'],
  ahead: ['Ahead', ArrowUp, 'gain'],
  watch: ['Watch', TriangleAlert, 'warn'],
  needs_renewal: ['Needs renewal', RefreshCw, 'warn'],
  budget_reached: ['Budget reached', OctagonAlert, 'warn'],
  unmapped: ['Unmapped', TriangleAlert, 'warn'],
  concern: ['Concern', OctagonAlert, 'loss'],
  failed: ['Failed', CircleX, 'loss'],
  behind: ['Behind', ArrowDown, 'loss'],
  withheld: ['Withheld', Ban, 'loss'],
  mismatch: ['Mismatch', OctagonAlert, 'loss'],
  waiting: ['Waiting', Clock, 'neutral'],
  running: ['Running', LoaderCircle, 'accent'],
  working: ['Working', LoaderCircle, 'accent'],
  loading: ['Loading', LoaderCircle, 'accent'],
  cancelled: ['Cancelled', Ban, 'neutral'],
  gaps: ['Gaps', CircleDashed, 'neutral'],
  missing: ['Missing', CircleDashed, 'neutral'],
  not_written: ['Not written', Circle, 'neutral'],
  not_disclosed: ['Not separately disclosed', CircleDashed, 'neutral'],
  not_reported: ['Not reported', CircleDashed, 'neutral'],
  no_data: ['No data', CircleDashed, 'neutral'],
  computed: ['Computed', Equal, 'neutral'],
  projected: ['Projected', ArrowUpRight, 'accent'],
  notes: ['Notes', CircleDashed, 'neutral'],
  warning: ['Warning', TriangleAlert, 'warn'],
} as const satisfies Record<string, [string, LucideIcon, keyof typeof tones]>

export type StatusName = keyof typeof statuses

type Props = {
  status: StatusName
  period?: string
  /** The service's own word, or a count, in place of the status's word. */
  label?: ReactNode
  /** Shows the icon alone, for a state too common to spell out; the word is still read. */
  iconOnly?: boolean
  /** Makes the status a button that shows what is behind it. */
  onOpen?: () => void
}

export function Status({ status, period, label, iconOnly, onOpen }: Props) {
  const [word, Icon, tone] = statuses[status]
  const content = (
    <>
      <Icon aria-hidden size={16} className={Icon === LoaderCircle ? 'animate-spin' : undefined} />
      <span className={iconOnly ? 'sr-only' : undefined}>
        {label ?? word}
        {period && ' · ' + period}
      </span>
    </>
  )
  const style = cx('inline-flex items-center gap-1.5 align-middle text-caption font-medium whitespace-nowrap', tones[tone])
  return onOpen ? (
    <button type="button" className={cx('hit rounded-control over:bg-hover', style)} onClick={onOpen}>
      {content}
    </button>
  ) : (
    <span className={style}>
      {content}
    </span>
  )
}
