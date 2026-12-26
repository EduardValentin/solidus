import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router'

import { createQueryClient } from '../api/queryClient.ts'
import { basePath } from '../api/basePath.ts'
import { AppRoutes } from './routes.tsx'

const queryClient = createQueryClient()

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter basename={basePath() || '/'}>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  )
}
