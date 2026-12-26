import { Button } from '../../ui/Button.tsx'
import { useJudgeItem, type JudgeTarget } from './useJudgeItem.ts'

export function JudgeAction({ plain, ...target }: JudgeTarget & { plain?: boolean }) {
  const { item, dialog } = useJudgeItem(target)
  return (
    <div className="flex flex-col items-start gap-1">
      <Button
        variant={plain ? 'plain' : 'secondary'}
        unavailable={item.unavailable}
        // A panel's title row has no room for another line.
        hideReason={plain}
        onClick={item.onSelect}
      >
        {item.label}
      </Button>
      {dialog}
    </div>
  )
}
