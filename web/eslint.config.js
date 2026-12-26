import js from '@eslint/js'
import jsxA11y from 'eslint-plugin-jsx-a11y-x'
import reactHooks from 'eslint-plugin-react-hooks'
import { defineConfig, globalIgnores } from 'eslint/config'
import globals from 'globals'
import tseslint from 'typescript-eslint'

import { placementOnly } from './scripts/placement.mjs'

const boundaries = [
  {
    selector: 'JSXOpeningElement[name.name=/^(button|select|input|textarea|dialog|table|details|summary|dl|fieldset)$/]',
    message: 'Use a shared component from src/ui.',
  },
  { selector: 'JSXAttribute[name.name="style"]', message: 'Use Tailwind or an existing UI component.' },
  { selector: 'Identifier[name=/^(matchMedia|useMediaQuery)$/]', message: 'Use useIsPhone or useIsWide.' },
  ...['Literal[value', 'TemplateElement[value.raw'].flatMap((node) => [
    {
      selector: node + String.raw`=/\((?:min-|max-)?(?:width|height|pointer|hover|orientation|prefers-[\w-]+)\s*[:<>]/]`,
      message: 'Keep media queries in ui/.',
    },
    { selector: node + String.raw`=/-\[|-\(|\[&/]`, message: 'Use Tailwind theme values or a shared primitive.' },
    {
      selector: node + String.raw`=/#(?:[a-fA-F0-9]{3,4}|[a-fA-F0-9]{6}|[a-fA-F0-9]{8})\b/]`,
      message: 'Use a colour role from the theme.',
    },
  ]),
]

const outsideUI = ['@base-ui/react', 'class-variance-authority', 'useMediaQuery']
const restrict = (...names) => ['error', { patterns: [{ regex: '(^|/)(' + names.join('|') + ')(/|\\.|$)' }] }]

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
    files: ['src/ui/**/*.{ts,tsx}'],
    rules: { 'no-restricted-imports': restrict('api', 'app', 'explanations', 'features', 'pages', 'panels', 'recharts') },
  },
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/ui/**'],
    plugins: { solidus: { rules: { 'placement-only': placementOnly } } },
    rules: {
      'solidus/placement-only': 'error',
      'no-restricted-syntax': ['error', ...boundaries],
      'no-restricted-imports': restrict(...outsideUI, 'recharts'),
    },
  },
  {
    files: ['src/features/**/*.{ts,tsx}', 'src/explanations/**/*.{ts,tsx}'],
    rules: { 'no-restricted-imports': restrict(...outsideUI, 'recharts', 'pages', 'app') },
  },
  {
    files: ['src/panels/**/*.{ts,tsx}'],
    rules: { 'no-restricted-imports': restrict(...outsideUI, 'recharts', 'features', 'pages', 'app') },
  },
  {
    files: ['src/panels/chart/**/*.{ts,tsx}'],
    rules: { 'no-restricted-imports': restrict(...outsideUI, 'features', 'pages', 'app') },
  },
  {
    files: ['scripts/**/*.mjs', 'e2e/**/*.ts', '*.{js,ts}'],
    languageOptions: { globals: globals.node },
  },
)
