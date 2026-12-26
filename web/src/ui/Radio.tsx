import type { ComponentProps } from 'react'
import { Check } from './Check.tsx'

export function Radio(props: ComponentProps<typeof Check>) {
  return <Check {...props} type="radio" />
}
