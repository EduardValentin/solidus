import type { JSX } from 'react'

import type { PanelData } from '../api/panels.ts'

export type PanelComponent = (props: { data: PanelData; level: 'trend' | 'all_data' }) => JSX.Element

const COMPONENTS: Record<string, PanelComponent> = {}

export function componentFor(type: string): PanelComponent | undefined {
  return Object.hasOwn(COMPONENTS, type) ? COMPONENTS[type] : undefined
}
