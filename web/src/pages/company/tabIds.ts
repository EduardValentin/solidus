import type { Tab } from '../../api/panels.ts'

// Neither is the fragment of the tab, which the browser would scroll to.
export const tabId = (tab: Tab) => `tab-${tab}`
export const panelId = (tab: Tab) => `tab-panel-${tab}`
