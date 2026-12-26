// @vitest-environment node
import { fileURLToPath } from 'node:url'

import { ESLint } from 'eslint'
import { expect, it } from 'vitest'

const eslint = new ESLint({ cwd: fileURLToPath(new URL('../', import.meta.url)) })
const page = 'src/pages/example/Probe.tsx'
const ui = 'src/ui/Probe.tsx'
const chart = 'src/panels/chart/Probe.tsx'

async function rules(filePath, source) {
  const [result] = await eslint.lintText(source, { filePath })
  return result.messages.map((message) => message.ruleId)
}

it('checks namespace imports and rejects a shorthand className', async () => {
  const example = "import * as UI from '../../ui/Button.tsx'; export const example = <UI.Button className />"
  expect(await rules(page, example)).toContain('solidus/placement-only')
})

it('checks literal prop spreads too', async () => {
  const example = "import { Button } from '../../ui/Button.tsx'; export const value = <Button {...{ className: 'bg-warn px-10' }} />"
  expect(await rules(page, example)).toContain('solidus/placement-only')
})

const button = (classes) => `import { Button as Action } from '../../ui/Button.tsx'
export const example = <Action className=${classes}>Add</Action>`

it.each([
  '"bg-warn px-10 text-heading"',
  '"medium:bg-warn"',
  '"px-10"',
  '"text-heading"',
  "{ok ? 'w-full' : 'bg-warn'}",
  '{customClasses}',
])('rejects restyling a shared control with %s', async (classes) => {
  expect(await rules(page, button(classes))).toContain('solidus/placement-only')
})

it.each([
  '"(max-width: 700px)"',
  '`(pointer: coarse)`',
  ...['button', 'dialog', 'select', 'textarea', 'input', 'table', 'details', 'summary', 'dl', 'fieldset'].map(
    (tag) => `<${tag} />`,
  ),
  '<div style={{ color: "rgb(1 2 3)", padding: 13 }} />',
  '<div className="w-(--anything)" />',
  '<div className="[&_button]:hidden" />',
  '<div className="bg-[red]" />',
  '<div className={`w-(--anything) ${width}`} />',
  '<div role="button" />',
  '<div role="table" />',
  '<rect fill="tomato" />',
  '<rect fill="#fedcba" />',
  '<path stroke="rgb(1 2 3)" />',
  '<path stroke={"oklch(90% .4 12)"} />',
  '<Icon color="red" />',
  '<div className="bg-red-500" />',
  '<div className="wide:text-sm" />',
  '<div className="rounded-lg" />',
  '<div className={`bg-${name}`} />',
  'window.matchMedia("(min-width: 700px)")',
  'useMediaQuery("(min-width: 700px)")',
])('rejects %s outside UI', async (expression) => {
  expect(await rules(page, 'export const probe = ' + expression)).toContain('no-restricted-syntax')
})

it.each([
  ['src/api/Probe.ts', '../pages/example/Example.tsx'],
  ['src/api/Probe.ts', '../features/companies/Example.tsx'],
  ['src/api/Probe.ts', '../ui/Button.tsx'],
  ['src/explanations/Probe.tsx', '../features/example/Probe.tsx'],
  ['src/explanations/Probe.tsx', '../panels/registry.ts'],
  [page, '../../app/Shell.tsx'],
  ['src/panels/line/Example.tsx', '../bar/Bar.tsx'],
  [page, '@base-ui/react/popover'],
  [page, 'class-variance-authority'],
  [page, 'recharts'],
  [page, '../../ui/useMediaQuery.ts'],
  [ui, '../api/runs.ts'],
  [ui, '../features/example/Probe.tsx'],
  [ui, '../pages/home/HomePage.tsx'],
  [ui, '../panels/registry.ts'],
  [ui, 'recharts'],
  ['src/features/research/Example.tsx', '../../pages/home/HomePage.tsx'],
  ['src/panels/frame/Example.tsx', '../../pages/home/HomePage.tsx'],
  ['src/panels/frame/Example.tsx', 'recharts'],
  [chart, '../../features/research/PanelReference.tsx'],
])('rejects %s importing %s', async (file, path) => {
  for (const statement of [`import '${path}'`, `import('${path}')`, `export * from '${path}'`]) {
    expect(await rules(file, statement)).toContain('solidus/imports')
  }
})

it.each([
  [page, button("{ok ? 'w-full' : 'ml-2'}")],
  [page, button("{ok ? 'w-full' : undefined}")],
  [page, button("{ok && 'w-full'}")],
  [page, button('{`absolute top-2 right-2 flex`}')],
  [page, button('"sticky top-0 inline-flex"')],
  [page, 'export const item = <a href="#cafe">Revenue -(cost)</a>'],
  [page, 'export const descriptions = ["#facade", "FY2024 -[restated]", /a-[b-z]/, "Bar (width: narrow)"]'],
  [page, "import '@vendor/app/client'"],
  [page, 'export const line = <path fill="none" stroke="var(--color-rule)" />'],
  ['src/api/Probe.ts', "import '../ui/format.ts'"],
  [chart, "import('recharts')"],
  [page, button('"w-full medium:max-w-80 -ml-3 flex-1 col-span-2 max-wide:hidden"')],
  [page, "import '../../ui/useIsPhone.ts'"],
  [ui, "import 'class-variance-authority'; import '@base-ui/react/popover'"],
  [ui, 'export const example = <details><summary>More</summary><table /><dl /><fieldset /></details>'],
  [ui, 'export const control = <button style={{ padding: 13 }} className="w-(--size) [&_svg]:hidden" />'],
  [ui, 'export const phone = window.matchMedia("(max-width: 760px)")'],
  ['src/features/research/Example.tsx', "import '../../panels/registry.ts'"],
  ['src/panels/frame/Example.tsx', "import '../../explanations/ExplainControl.tsx'"],
  [chart, "import 'recharts'"],
])('accepts %s using %s', async (file, source) => {
  expect(await rules(file, source)).toEqual([])
})
