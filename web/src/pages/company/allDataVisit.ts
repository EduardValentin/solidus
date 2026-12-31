import { createContext } from 'react'

export const AllDataVisit = createContext<ReadonlySet<number>>(new Set())
