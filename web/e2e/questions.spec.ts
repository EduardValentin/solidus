import { expect, test, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'
import { NO_PROJECTIONS, NO_UPDATE, run } from './support.ts'

type Schemas = components['schemas']
type Message = Schemas['ThreadMessage']
type State = Message['reply']['state']

const NIKE: Schemas['CompanyEntry'] = {
  ticker: 'NKE',
  name: 'NIKE, Inc.',
  favourite: false,
  depth: 'loaded',
  loaded_at: '2026-12-25T12:00:00Z',
  refreshed_at: null,
  warning: null,
  jobs: [],
  attention: [],
  revenue: { years: [{ fiscal_year: 2026, value: 46_400_000_000 }], growth_pct: 0.2, compared_with: 2025, last_known: null },
}

const message = (id: number, text: string, state: State, answer: string | null): Message => ({
  id,
  text,
  sent_at: `2026-12-${String(id).padStart(2, '0')}T12:00:00+00:00`,
  reply: { run_id: 100 + id, state, text: answer, error: null, started_runs: [] },
})

const group = (...messages: Message[]): Schemas['QuestionGroup'] => {
  const newest = messages[messages.length - 1]
  return {
    question_id: messages[0].id,
    question: messages[0].text,
    last_activity: newest.sent_at,
    follow_ups: messages.length - 1,
    state: newest.reply.state,
    can_follow_up: messages.some((each) => each.reply.state === 'done'),
    messages,
  }
}

async function answerFromTheMocks(page: Page, origin: string, keepWorking = false, extra = '') {
  const elsewhere: string[] = []
  const unmocked: string[] = []
  const sent: Schemas['MessageSend'][] = []
  const older = [message(1, 'Who runs the company?', 'done', 'Elliott Hill runs it (management).')]
  const groups = [older, [message(2, 'What is the dividend?', 'done', 'It pays $1.57 per share (metrics, FY2026).' + extra)]]
  let writing: Message | null = null

  const thread = (): Schemas['Thread'] => {
    const answered = writing
    const listed = [...groups].sort((a, b) => b[b.length - 1].id - a[a.length - 1].id)
    const shown: Schemas['Thread'] = {
      company: 'NKE',
      working: answered && {
        question_id: listed[0][0].id,
        message_id: answered.id,
        run_id: answered.reply.run_id,
      },
      groups: listed.map((messages) => group(...structuredClone(messages))),
      more: 0,
    }
    // The reply ends after the page has been told once that it is being written.
    if (answered && !keepWorking) {
      answered.reply.state = 'done'
      answered.reply.text = answered.id === 3 ? 'Revenue was $46.4 billion (metrics, FY2026).' : 'It was $46.3 billion (metrics, FY2025).'
      writing = null
    }
    return shown
  }

  const send = (asked: Schemas['MessageSend']): Schemas['SentMessage'] => {
    sent.push(asked)
    const id = 2 + sent.length
    writing = message(id, asked.text, 'working', null)
    const followed = groups.find((messages) => messages[0].id === asked.follow_up_to)
    if (followed) followed.push(writing)
    else groups.push([writing])
    return { message: structuredClone(writing), question_id: asked.follow_up_to ?? id, run_id: writing.reply.run_id }
  }

  const mocks: Record<string, (body: unknown) => unknown> = {
    'GET /api/companies': () => [NIKE],
    'GET /api/companies/NKE': () => ({ ...NIKE, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/companies/NKE/layout': () => ({
      company: 'NKE',
      template: { id: 1, name: 'Standard', is_default: true },
      grid: { columns: 12 },
      latest_periods: { FY: null, Q: null },
      tabs: [{ key: 'overview', label: 'Overview' }],
      panels: [],
      hidden: [],
      defaults: [],
      more: 0,
    }),
    'GET /api/projections': () => NO_PROJECTIONS,
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/runs/103': () => run(103, 'completed'),
    'GET /api/runs/104': () => run(104, 'completed'),
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/notebook': () => ({ edits: [] }),
    'GET /api/companies/NKE/thread': thread,
    'POST /api/companies/NKE/thread': (body) => send(body as Schemas['MessageSend']),
  }

  await page.route('**/*', async (route: Route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin) {
      elsewhere.push(url.href)
      return route.abort()
    }
    if (!url.pathname.startsWith('/api/')) return route.continue()
    const asked = `${request.method()} ${url.pathname}`
    if (!mocks[asked]) {
      unmocked.push(asked)
      return route.abort()
    }
    return route.fulfill({ json: mocks[asked](request.postDataJSON()) })
  })

  return { elsewhere, unmocked, sent }
}

test('asks a question, reads the reply and follows up on an older one', async ({ page, baseURL }) => {
  const { elsewhere, unmocked, sent } = await answerFromTheMocks(page, new URL(baseURL!).origin)

  await page.goto('/companies/NKE/questions')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()

  await page.getByRole('textbox', { name: 'Ask a new question about NIKE, Inc.' }).fill('What was revenue?')
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(page.getByText('Revenue was $46.4 billion (metrics, FY2026).')).toBeVisible()

  const older = page.locator('#question-1')
  await older.locator('summary').click()
  await older.getByRole('textbox', { name: /Ask a follow-up to this question/ }).fill('And the year before?')
  await older.getByRole('button', { name: 'Send follow-up' }).click()

  await expect(older.getByRole('heading', { name: 'And the year before?' })).toBeFocused()
  await expect(older.getByText('It was $46.3 billion (metrics, FY2025).')).toBeVisible()
  await expect(page.locator('details').first()).toHaveAttribute('id', 'question-1')

  expect(sent).toEqual([{ text: 'What was revenue?' }, { text: 'And the year before?', follow_up_to: 1 }])
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

for (const width of [1440, 390]) {
  test(`the filter's placeholder fits its field at ${width} px`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height: 900 })
    await answerFromTheMocks(page, new URL(baseURL!).origin)

    await page.goto('/companies/NKE/questions')
    const filter = page.getByRole('searchbox', { name: 'Filter' })
    // Typed in as a value, the placeholder's words tell whether the field can show all of them.
    await filter.fill((await filter.getAttribute('placeholder'))!)

    expect(await filter.evaluate((input) => input.scrollWidth - input.clientWidth)).toBe(0)
  })
}

test('closing the assistant exits fold mode before the next tap', async ({ page, baseURL }) => {
  await answerFromTheMocks(page, new URL(baseURL!).origin, false, '\n\nPaid quarterly.')
  await page.goto('/companies/NKE')
  const ask = page.getByRole('button', { name: 'Ask', exact: true })
  await ask.click()
  const assistant = page.getByRole('complementary', { name: 'Research assistant' })
  const menu = assistant.getByRole('button', { name: 'Edit paragraph' }).first()
  await menu.click()
  await page.getByRole('button', { name: 'Fold into…' }).click()
  await assistant.getByRole('button', { name: 'Close assistant' }).click()
  await ask.click()
  await expect(menu).toBeVisible()
  await expect(assistant.getByRole('button', { name: 'Fold into Paid quarterly.' })).toHaveCount(0)
})

for (const width of [320, 1440]) {
  test.describe(`quote an answer at ${width}px`, () => {
    test.use({ hasTouch: width === 320, viewport: { width, height: 780 } })

    test('folds a paragraph in place and shows the draft when the run finishes', async ({ page, baseURL }) => {
      await answerFromTheMocks(page, new URL(baseURL!).origin, false, '\n\nPaid quarterly.')
      const result = 'It pays $1.57 per share each quarter (metrics, FY2026).'
      let complete = false
      await page.route('**/api/runs', route => route.request().method() === 'POST'
        ? route.fulfill({ json: run(109, 'running') }) : route.fallback())
      await page.route('**/api/runs/109', route => route.fulfill({
        json: complete ? { ...run(109, 'completed'), result } : run(109, 'running'),
      }))
      await page.goto('/companies/NKE')
      await page.getByRole('button', { name: 'Ask', exact: true }).click()
      const assistant = page.getByRole('complementary', { name: 'Research assistant' })
      if (width === 320) await assistant.getByRole('button', { name: 'Edit paragraph' }).first().tap()
      else {
        await assistant.getByText(/It pays/).evaluate(element => {
          const text = element.firstChild!
          document.getSelection()!.setBaseAndExtent(text, 8, text, text.textContent!.length)
        })
        await page.getByRole('button', { name: 'Edit', exact: true }).click()
      }
      await expect(page.getByRole('dialog', { name: 'Selected passage' })).toBeVisible()
      await page.getByRole('button', { name: 'Fold into…' }).click()
      const destination = assistant.getByRole('button', { name: 'Fold into Paid quarterly.' })
      await expect(destination).toBeVisible()
      if (width === 320) await destination.tap()
      else await destination.press('Enter')
      await expect(assistant.getByText(/Agent working/)).toBeVisible()
      complete = true
      await expect(assistant.getByText(result)).toBeVisible()
      await assistant.getByRole('button', { name: 'Discard' }).click()
      await expect(assistant.getByText('Paid quarterly.')).toBeVisible()
    })

    test('attaches a passage to its own conversation and preserves the draft', async ({ page, baseURL }) => {
      const { sent } = await answerFromTheMocks(page, new URL(baseURL!).origin, true)
      await page.goto('/companies/NKE')
      await page.getByRole('button', { name: 'Ask', exact: true }).click()
      const assistant = page.getByRole('complementary', { name: 'Research assistant' })
      const answer = assistant.getByText(/It pays/)
      const ask = assistant.getByRole('button', { name: 'Ask in side chat' })
      const field = assistant.getByRole('textbox', { name: /Ask a follow-up/ })
      async function quote() {
        if (width === 320) await answer.tap()
        const highlight = await answer.evaluate((element) => {
          const text = element.firstChild!
          const selection = document.getSelection()!
          selection.setBaseAndExtent(text, 8, text, 23)
          return selection.getRangeAt(0).getBoundingClientRect().toJSON()
        })
        if (width === 320) {
          await expect(ask).toBeHidden()
          await page.touchscreen.tap(highlight.x + highlight.width / 2, highlight.y + highlight.height / 2)
        }
        await expect(ask).toBeInViewport({ ratio: 1 })
        const menu = (await ask.boundingBox())!
        expect(menu.y - highlight.bottom).toBeCloseTo(8, 0)
        expect(menu.x).toBeLessThan(highlight.right)
        expect(menu.x + menu.width).toBeGreaterThan(highlight.left)
        if (width === 320) await ask.tap()
        else await ask.click()
      }

      await quote()
      await expect(field).toBeFocused()
      await field.fill('How often?')
      await assistant.getByRole('button', { name: 'Remove quote' }).click()
      await expect(assistant.locator('blockquote')).toHaveCount(0)
      await quote()
      await expect(field).toHaveValue('How often?')
      await expect(assistant.locator('blockquote')).toHaveText('$1.57 per share')
      await assistant.getByRole('button', { name: 'Send follow-up' }).click()

      await expect(assistant.getByRole('heading', { name: 'How often?' })).toBeFocused()
      await expect(assistant.locator('blockquote')).toHaveText('$1.57 per share')
      await expect(assistant.getByText('Working', { exact: true })).toHaveCount(1)
      await expect(assistant.getByRole('link', { name: 'View run' })).toHaveCount(0)
      await expect(assistant.getByRole('button', { name: 'Follow up', exact: true })).toHaveCount(0)
      expect(sent).toEqual([{ text: 'Quoted from the answer\n> $1.57 per share\n\nHow often?', follow_up_to: 2 }])
    })
  })
}

test('quotes a passage from an older question in the full history', async ({ page, baseURL }) => {
  const { sent } = await answerFromTheMocks(page, new URL(baseURL!).origin)
  await page.goto('/companies/NKE/questions')
  const older = page.locator('#question-1')
  await older.locator('summary').click()
  await older.getByText(/runs it/).selectText()
  await page.getByRole('button', { name: 'Ask about selection' }).click()
  const draft = older.getByRole('textbox')
  await expect(draft).toBeFocused()
  await draft.fill('Why?')
  await older.getByRole('button', { name: 'Send follow-up' }).click()

  await expect(older.getByRole('heading', { name: 'Why?' })).toBeFocused()
  expect(sent).toEqual([{ text: 'Quoted from the answer\n> Elliott Hill runs it (management).\n\nWhy?', follow_up_to: 1 }])
})

test('opens the selection action on mouse release and dismisses it without closing chat', async ({ page, baseURL }) => {
  await answerFromTheMocks(page, new URL(baseURL!).origin)
  await page.goto('/companies/NKE')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  const assistant = page.getByRole('complementary', { name: 'Research assistant' })
  const menu = assistant.getByRole('button', { name: 'Ask in side chat' })
  const answer = assistant.getByText(/It pays/)
  await expect(answer).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const { x, y, height } = (await answer.boundingBox())!
  await page.mouse.move(x, y + height / 2)
  await page.mouse.down()
  await page.mouse.move(x + 95, y + height / 2, { steps: 6 })
  await expect(menu).toBeHidden()
  await page.mouse.up()
  await expect(menu).toBeVisible()
  await page.keyboard.press('Escape')

  await expect(menu).toBeHidden()
  await expect(assistant).toBeVisible()
})
