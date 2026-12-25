import type { Run } from '../../api/runs.ts'
import { dollars } from '../../ui/format.ts'

const tokens = (count: number) => count.toLocaleString('en-US')

/** What the run has used, as the service counts it. */
export function UsageSummary({ run }: { run: Run }) {
  // A run that broke off may not have reported its last price.
  const least = run.status === 'failed' ? 'At least ' : ''

  return (
    <div className="my-14">
      <label className="flex flex-col gap-4 text-size-note">
        {`${least}${dollars(run.estimated_usd)} of ${dollars(run.budget_usd)} estimated`}
        <progress max={run.budget_usd} value={run.estimated_usd} />
      </label>
      {run.usage.length > 0 && (
        <ul className="my-8 text-size-note">
          {run.usage.map((each) => (
            <li key={each.model}>
              {each.model}: {tokens(each.input_tokens)} input, {tokens(each.output_tokens)} output,{' '}
              {tokens(each.cache_read_tokens)} cache read, {tokens(each.cache_write_tokens)} cache write tokens
            </li>
          ))}
        </ul>
      )}
      <p className="my-4 text-size-note text-muted">{run.estimate_note}</p>
    </div>
  )
}
