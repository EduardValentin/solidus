import { Route, Routes } from 'react-router'

import { HomePage } from '../pages/home/HomePage.tsx'
import { QuestionsPage } from '../pages/questions/QuestionsPage.tsx'
import { Shell } from './Shell.tsx'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/companies/:ticker/questions" element={<QuestionsPage />} />
      </Route>
    </Routes>
  )
}
