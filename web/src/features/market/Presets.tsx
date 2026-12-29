import { Trash2 } from 'lucide-react'
import { useState } from 'react'

import { Button, IconButton } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'

type Preset = { name: string; averages: string[]; figures: string[] }
const storageKey = 'solidus.indicators.v1'

function readPresets(): Preset[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(storageKey) ?? '[]')
    return Array.isArray(saved) ? saved.filter((p) =>
      typeof p?.name === 'string' && Array.isArray(p.averages) && Array.isArray(p.figures) &&
      [...p.averages, ...p.figures].every((key) => typeof key === 'string')
    ) : []
  } catch {
    return []
  }
}

type Props = {
  averages: string[]
  figures: string[]
  available: string[]
  apply: (preset: Preset) => void
}

export function Presets({ averages, figures, available, apply }: Props) {
  const [saved, setSaved] = useState(readPresets)
  const [input, setInput] = useState('')
  const [error, setError] = useState(false)
  const name = input.trim()
  const exists = saved.some((p) => p.name === name)
  function write(next: Preset[]) {
    try {
      localStorage.setItem(storageKey, JSON.stringify(next))
      setSaved(next)
      setInput('')
      setError(false)
    } catch {
      setError(true)
    }
  }
  return (
    <div className="grid gap-2">
      {saved.map((preset) => {
        const missing = [...preset.averages, ...preset.figures].some((key) => !available.includes(key))
        return (
          <div key={preset.name} className="flex items-center justify-between gap-2">
            <Button variant="plain" unavailable={missing && 'Some indicators are unavailable for this company.'}
              onClick={() => apply(preset)}>{preset.name}</Button>
            <IconButton icon={Trash2} label={'Delete ' + preset.name} onClick={() => write(saved.filter((p) => p !== preset))} />
          </div>
        )
      })}
      <form className="flex items-end gap-2" onSubmit={(event) => {
        event.preventDefault()
        if (name && (averages.length || figures.length)) {
          write([...saved.filter((p) => p.name !== name), { name, averages, figures }])
        }
      }}>
        <Field label="Preset name" className="flex-1" maxLength={50} value={input} onChange={(e) => setInput(e.target.value)} />
        <Button type="submit" unavailable={!name || !(averages.length || figures.length)}>{exists ? 'Update' : 'Save'}</Button>
      </form>
      <p className="text-caption text-quiet">Save selected indicators for any company in this browser.</p>
      {error && <p role="alert">Could not save changes in this browser.</p>}
    </div>
  )
}
