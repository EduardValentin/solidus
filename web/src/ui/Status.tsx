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
  not_reported: ['Not reported', CircleDashed, 'neutral'],
  no_data: ['No data', CircleDashed, 'neutral'],
  computed: ['Computed', Equal, 'neutral'],
  projected: ['Projected', ArrowUpRight, 'accent'],
} as const satisfies Record<string, [string, LucideIcon, keyof typeof tones]>

export type StatusName = keyof typeof statuses

export function Status({ status, period }: { status: StatusName; period?: string }) {
  const [word, Icon, tone] = statuses[status]
  return (
    <span data-ui="" className={cx('inline-flex items-center gap-1.5 text-caption font-medium', tones[tone])}>
      <Icon aria-hidden size={16} className={Icon === LoaderCircle ? 'animate-spin' : undefined} />
      {word}
      {period && ' · ' + period}
    </span>
  )
}
