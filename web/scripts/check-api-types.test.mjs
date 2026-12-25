// @vitest-environment node
import { execFileSync, spawnSync } from 'node:child_process'
import { appendFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'

const script = (name) => fileURLToPath(new URL(name, import.meta.url))
const generated = mkdtempSync(join(tmpdir(), 'api-types-'))
const check = () => spawnSync('node', [script('check-api-types.mjs'), generated], { encoding: 'utf8' })

describe('check-api-types', { timeout: 120_000 }, () => {
  beforeAll(() => {
    execFileSync('node', [script('generate-api-types.mjs'), generated])
  }, 120_000)

  afterAll(() => rmSync(generated, { recursive: true, force: true }))

  it('exits 0 when the committed files match', () => {
    expect(check()).toMatchObject({ status: 0 })
  })

  it('exits 1 and names the command when they differ', () => {
    appendFileSync(join(generated, 'schema.d.ts'), '// stale\n')

    const ran = check()

    expect(ran.status).toBe(1)
    expect(ran.stderr).toContain('schema.d.ts')
    expect(ran.stderr).toContain('pnpm --dir web generate-api-types')
  })
})
