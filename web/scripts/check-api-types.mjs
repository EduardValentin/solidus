import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

import { COMMITTED, FILES, generate } from './generate-api-types.mjs'

const committed = resolve(process.argv[2] ?? COMMITTED)
const fresh = mkdtempSync(join(tmpdir(), 'api-types-'))
const text = (path) => (existsSync(path) ? readFileSync(path, 'utf8') : null)

try {
  await generate(fresh)
  const stale = FILES.filter((file) => text(join(committed, file)) !== text(join(fresh, file)))
  if (stale.length > 0) {
    console.error(
      `${stale.join(' and ')} in web/src/api differ from the service's OpenAPI description; ` +
        'run `pnpm --dir web generate-api-types` and commit the result.',
    )
    process.exitCode = 1
  }
} finally {
  rmSync(fresh, { recursive: true, force: true })
}
