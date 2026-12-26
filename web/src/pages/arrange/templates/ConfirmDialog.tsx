import { Button } from '../../../ui/Button.tsx'
import { Dialog } from '../../../ui/Dialog.tsx'

type Props = { title: string; sentences: string[]; action: string; onClose: (confirmed: boolean) => void }

export function ConfirmDialog({ title, sentences, action, onClose }: Props) {

  return (
    <Dialog open title={title} onClose={() => onClose(false)}>
      {sentences.map((sentence) => (
        <p key={sentence} className="mb-14">
          {sentence}
        </p>
      ))}
      <Button className="mr-9" onClick={() => onClose(true)}>
        {action}
      </Button>
    </Dialog>
  )
}
