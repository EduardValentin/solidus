import { useCallback, useSyncExternalStore } from 'react'

/** Whether the screen answers a media query, for what the style sheet cannot change. */
export function useMediaQuery(media: string) {
  const subscribe = useCallback(
    (changed: () => void) => {
      const query = window.matchMedia(media)
      query.addEventListener('change', changed)
      return () => query.removeEventListener('change', changed)
    },
    [media],
  )
  return useSyncExternalStore(subscribe, () => window.matchMedia(media).matches)
}
