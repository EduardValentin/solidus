import js from '@eslint/js'
import jsxA11y from 'eslint-plugin-jsx-a11y-x'
import reactHooks from 'eslint-plugin-react-hooks'
import { defineConfig, globalIgnores } from 'eslint/config'
import globals from 'globals'
import tseslint from 'typescript-eslint'

import { imports } from './scripts/imports.mjs'
import { placementOnly } from './scripts/placement.mjs'

const boundaries = [
  {
    selector: 'JSXOpeningElement[name.name=/^(button|select|input|textarea|dialog|table|details|summary|dl|fieldset)$/]',
    message: 'Use a shared component from src/ui.',
  },
  { selector: 'JSXAttribute[name.name="role"] Literal[value=/^(button|table)$/]', message: 'Use a shared control or table.' },
  { selector: 'JSXAttribute[name.name="style"]', message: 'Use Tailwind or an existing UI component.' },
  { selector: 'Identifier[name=/^(matchMedia|useMediaQuery)$/]', message: 'Use useIsPhone or useIsWide.' },
  ...['Literal[value', 'TemplateElement[value.raw'].flatMap((node) => [
    {
      selector: node + String.raw`=/^\s*\((?:min-|max-)?(?:width|height|pointer|hover|orientation|prefers-[\w-]+)\s*[:<>]/]`,
      message: 'Keep media queries in ui/.',
    },
    {
      selector: 'JSXAttribute[name.name="className"] ' + node +
        String.raw`=/-\[|-\(|\[&|#[a-fA-F0-9]{3}|(?:^|[\s:])(?:(?:text|rounded)-(?:xs|sm|base|md|lg|\d*xl)|(?:bg|text|border|ring|fill|stroke|outline|decoration|from|via|to|shadow)-[a-z]+-\d{2,3})\b/]`,
      message: 'Use a size or colour from the theme.',
    },
    {
      selector: 'JSXAttribute[name.name=/^(color|fill|stroke|stopColor)$/] ' + node +
        String.raw`=/^(?!(?:none|currentColor|transparent)$|var\(--color-|url\().+/]`,
      message: 'Use a colour role from the theme.',
    },
  ]),
  {
    selector: 'JSXAttribute[name.name="className"] TemplateElement[tail=false][value.raw=/-$/]',
    message: 'Write complete Tailwind class names.',
  },
]

export default defineConfig(
  globalIgnores(['dist', 'src/api/schema.d.ts']),
  js.configs.recommended,
  tseslint.configs.recommended,
  {
    files: ['src/**/*.{ts,tsx}'],
    extends: [reactHooks.configs.flat.recommended, jsxA11y.configs.recommended],
    languageOptions: { globals: globals.browser },
    plugins: { solidus: { rules: { imports, 'placement-only': placementOnly } } },
    rules: { 'solidus/imports': 'error' },
  },
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/ui/**'],
    rules: { 'solidus/placement-only': 'error', 'no-restricted-syntax': ['error', ...boundaries] },
  },
  {
    files: ['scripts/**/*.mjs', 'e2e/**/*.ts', '*.{js,ts}'],
    languageOptions: { globals: globals.node },
  },
)
