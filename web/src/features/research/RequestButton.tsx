import { Button } from '../../ui/Button.tsx'
import { useResearchWork } from './useResearchWork.ts'

type Props = {
  ticker: string
  label: string
  onClick: () => void
}

export function RequestButton({ ticker, label, onClick }: Props) {
  const { unavailable } = useResearchWork(ticker)
  return (
    <div className="flex flex-col items-start gap-1">
      <Button unavailable={unavailable} onClick={onClick}>
        {label}
      </Button>
    </div>
  )
}
