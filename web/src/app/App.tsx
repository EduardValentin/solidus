import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router'

import { basePath } from './basePath.ts'
import { AppRoutes } from './routes.tsx'

const queryClient = new QueryClient()

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter basename={basePath() || '/'}>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  )
}
