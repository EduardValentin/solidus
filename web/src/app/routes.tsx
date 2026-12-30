import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router'

import { ArrangePage } from '../pages/arrange/ArrangePage.tsx'
import { CompanyPage } from '../pages/company/CompanyPage.tsx'
import { HomePage } from '../pages/home/HomePage.tsx'
import { LayoutTemplatesPage } from '../pages/layout-templates/LayoutTemplatesPage.tsx'
import { ProjectionPage } from '../pages/projection/ProjectionPage.tsx'
import { ProjectionsPage } from '../pages/projections/ProjectionsPage.tsx'
import { QuestionsPage } from '../pages/questions/QuestionsPage.tsx'
import { ResearchPage } from '../pages/research/ResearchPage.tsx'
import { UsagePage } from '../pages/usage/UsagePage.tsx'
import { NotFoundPage } from '../pages/notFound/NotFoundPage.tsx'
import { RunsPage } from '../pages/runs/RunsPage.tsx'
import { CompanyWorkspace } from '../features/company/CompanyWorkspace.tsx'
import { Shell } from './Shell.tsx'

const SystemPage = import.meta.env.DEV ? lazy(() => import('./SystemPage.tsx')) : null

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        {SystemPage && (
          <Route
            path="/system"
            element={
              <Suspense>
                <SystemPage />
              </Suspense>
            }
          />
        )}
        <Route path="/" element={<HomePage />} />
        <Route path="/companies/:ticker/arrange" element={<ArrangePage />} />
        <Route path="/companies/:ticker" element={<CompanyWorkspace />}>
          <Route index element={<CompanyPage />} />
          <Route path="questions" element={<QuestionsPage />} />
          <Route path="research" element={<ResearchPage />} />
          <Route path="projection" element={<ProjectionPage />} />
        </Route>
        <Route path="/projections" element={<ProjectionsPage />} />
        <Route path="/layout-templates" element={<LayoutTemplatesPage />} />
        <Route path="/runs" element={<RunsPage />} />
        <Route path="/usage" element={<UsagePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
