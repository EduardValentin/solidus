import js from '@eslint/js'
import jsxA11y from 'eslint-plugin-jsx-a11y-x'
import reactHooks from 'eslint-plugin-react-hooks'
import { defineConfig, globalIgnores } from 'eslint/config'
import globals from 'globals'
import tseslint from 'typescript-eslint'

const legacyPages = [
  'src/features/explanations/ExplainRow.tsx',
  'src/features/explanations/HistoryPlace.tsx',
  'src/features/projection/AssumptionCell.tsx',
  'src/features/projection/CaseSummary.tsx',
  'src/features/projection/Reasoning.tsx',
  'src/features/research/JudgmentList.tsx',
  'src/features/research/JudgmentMarker.tsx',
  'src/features/research/SectionProse.tsx',
  'src/features/research/WithheldSection.tsx',
  'src/features/runs/BudgetDialog.tsx',
  'src/features/runs/StartRunDialog.test.tsx',
  'src/features/thread/AskQuestion.tsx',
  'src/features/thread/Exchange.tsx',
  'src/features/thread/FollowUpForm.tsx',
  'src/features/thread/QuestionGroup.tsx',
  'src/pages/arrange/ArrangePage.tsx',
  'src/pages/company/FindFigure.tsx',
  'src/pages/company/TabBar.tsx',
  'src/pages/company/gridPlace.test.ts',
  'src/pages/company/gridPlace.ts',
  'src/pages/home/CompanyRow.tsx',
  'src/pages/notFound/NotFoundPage.tsx',
  'src/pages/research/ResearchPage.tsx',
  'src/pages/usage/UsageTable.tsx',
  'src/panels/chart/ChartPanel.tsx',
  'src/panels/chart/Inspect.tsx',
  'src/panels/frame/DetailSlider.tsx',
  'src/panels/frame/Headline.tsx',
  'src/panels/frame/PanelFrame.test.tsx',
  'src/panels/frame/PanelFrame.tsx',
  'src/panels/frame/tableParts.tsx',
]

const boundaries = [
  { selector: 'JSXOpeningElement[name.name=/^(button|select|input|textarea|dialog)$/]', message: 'Use a shared control from src/ui.' },
  ...['Literal[value', 'TemplateElement[value.raw'].flatMap(node => [
    { selector: node + String.raw`=/-\[/]`, message: 'Use Tailwind theme values or a shared primitive.' },
    { selector: node + String.raw`=/#(?:[a-fA-F0-9]{3,4}|[a-fA-F0-9]{6}|[a-fA-F0-9]{8})\b/]`, message: 'Use a colour role from the theme.' },
  ]),
]

export default defineConfig(
  globalIgnores(['dist', 'src/api/schema.d.ts']),
  js.configs.recommended,
  tseslint.configs.recommended,
  {
    files: ['src/**/*.{ts,tsx}'],
    extends: [reactHooks.configs.flat.recommended, jsxA11y.configs.recommended],
    languageOptions: { globals: globals.browser },
  },
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/ui/**', ...legacyPages],
    rules: {
      'no-restricted-syntax': ['error', ...boundaries],
      'no-restricted-imports': ['error', { patterns: ['@base-ui/react', '@base-ui/react/*'] }],
    },
  },
  {
    files: ['scripts/**/*.mjs', 'e2e/**/*.ts', '*.{js,ts}'],
    languageOptions: { globals: globals.node },
  },
)
