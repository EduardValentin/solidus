import { useMediaQuery } from './useMediaQuery.ts'

/** Whether the screen is as narrow as a phone's, for what the style sheet cannot change, such as the reading order. */
export const useIsPhone = () => useMediaQuery('(max-width: 760px)')

export const useIsWide = () => useMediaQuery('(min-width: 1001px)')

export const useFullScreenAssistant = () => useMediaQuery('(width <= 760px), (width < 1001px) and (height <= 480px)')
