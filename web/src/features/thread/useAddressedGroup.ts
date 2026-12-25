import { useEffect, useState } from 'react'
import { useLocation } from 'react-router'

type History = { hasNextPage: boolean; isFetching: boolean; isError: boolean; fetchNextPage: () => unknown }

/** Opens and scrolls to the group the address names, reading older pages until it is found. */
export function useAddressedGroup(shown: number[], history: History, open: (questionId: number) => void) {
  const { hash, key } = useLocation()
  const [arrived, setArrived] = useState<{ key: string; id: number }>()
  const named = Number(/^#question-(\d+)$/.exec(hash)?.[1]) || null
  const waiting = named !== null && arrived?.key !== key
  const found = waiting && shown.includes(named)

  if (found) {
    setArrived({ key, id: named })
    open(named)
  }

  const { hasNextPage, isFetching, isError, fetchNextPage } = history
  useEffect(() => {
    if (waiting && !found && hasNextPage && !isFetching && !isError) fetchNextPage()
  }, [waiting, found, hasNextPage, isFetching, isError, fetchNextPage])

  useEffect(() => {
    if (arrived) document.getElementById(`question-${arrived.id}`)?.scrollIntoView()
  }, [arrived])
}
