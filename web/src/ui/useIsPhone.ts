import { useMediaQuery } from './useMediaQuery.ts'

/** Whether the screen is as narrow as a phone's, for what the style sheet cannot change, such as the reading order. */
export const useIsPhone = () => useMediaQuery('(max-width: 670px)')
