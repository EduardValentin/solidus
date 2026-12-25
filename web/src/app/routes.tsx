import { Route, Routes } from 'react-router'

import { CompanyPage } from '../pages/company/CompanyPage.tsx'
import { HomePage } from '../pages/home/HomePage.tsx'
import { NotFoundPage } from '../pages/notFound/NotFoundPage.tsx'
import { Shell } from './Shell.tsx'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/companies/:ticker" element={<CompanyPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
