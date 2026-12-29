"""Compare repeatable statement collections using the same SEC cache and correction database."""
import argparse
import json
from pathlib import Path

from solidus.app.runtime import build_context
from solidus.collection.usecases.facade import candidate_breakdowns, derive_company


def snapshot(context, ticker):
    result = derive_company(context, ticker=ticker)
    return {
        "filings": sorted(result.parsed),
        "lines": {f"{v.fiscal_year}/{v.line_item}": [v.status, v.value]
                  for v in result.values if v.period_type == "FY"},
        "metrics": {f"{m.fiscal_year}/{m.metric}": m.value for m in result.metrics if m.period_type == "FY"},
        "checks": sorted(f"{c.fiscal_year}/{c.name}" for c in result.checks if c.status == "fail"),
        "breakdowns": sorted({b.name for b in [*result.saved.breakdowns, *candidate_breakdowns(result)]}),
    }


def compare(before, after):
    changes = {}
    for kind in ("lines", "metrics"):
        previous, current = before[kind], after[kind]
        changes[kind] = sorted(k for k, v in previous.items()
                               if (v[1] if kind == "lines" else v) is not None
                               and (k not in current or (current[k][1] != v[1] if kind == "lines" else current[k] != v)))
    changes["new_failures"] = sorted(set(after["checks"]) - set(before["checks"]))
    changes["lost_breakdowns"] = sorted(set(before["breakdowns"]) - set(after["breakdowns"]))
    changes["different_filings"] = before["filings"] != after["filings"]
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tickers", nargs="+")
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    context = build_context()
    baseline = json.loads(args.baseline.read_text()) if args.baseline else {}
    output = {}
    review = False
    for ticker in args.tickers:
        data = snapshot(context, ticker)
        data["gaps"] = sum(status in ("unmapped", "mismatch") for status, _ in data["lines"].values())
        data["missing_metrics"] = sum(v is None for v in data["metrics"].values())
        if args.baseline:
            data["review"] = compare(baseline[ticker], data)
            review |= any(data["review"].values())
        output[ticker] = data
    print(json.dumps(output, sort_keys=True))
    return int(review)


if __name__ == "__main__":
    raise SystemExit(main())
