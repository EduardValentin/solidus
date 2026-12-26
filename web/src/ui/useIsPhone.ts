import { useSyncExternalStore } from 'react'

const PHONE = '(max-width: 670px)'

function subscribe(changed: () => void) {
  const query = window.matchMedia(PHONE)
  query.addEventListener('change', changed)
  return () => query.removeEventListener('change', changed)
}

/** Whether the screen is as narrow as a phone's, for what the style sheet cannot change, such as the reading order. */
export const useIsPhone = () => useSyncExternalStore(subscribe, () => window.matchMedia(PHONE).matches)
