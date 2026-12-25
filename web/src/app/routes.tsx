import { Route, Routes } from 'react-router'

import { CompanyPage } from '../pages/company/CompanyPage.tsx'
import { HomePage } from '../pages/home/HomePage.tsx'
import { ProjectionPage } from '../pages/projection/ProjectionPage.tsx'
import { QuestionsPage } from '../pages/questions/QuestionsPage.tsx'
import { UsagePage } from '../pages/usage/UsagePage.tsx'
import { NotFoundPage } from '../pages/notFound/NotFoundPage.tsx'
import { Shell } from './Shell.tsx'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/companies/:ticker" element={<CompanyPage />} />
        <Route path="/companies/:ticker/questions" element={<QuestionsPage />} />
        <Route path="/companies/:ticker/projection" element={<ProjectionPage />} />
        <Route path="/usage" element={<UsagePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
