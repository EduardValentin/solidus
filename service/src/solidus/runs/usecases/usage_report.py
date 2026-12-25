from collections.abc import Callable, Sequence
from dataclasses import asdict

from solidus.runs.ports.facade import UsageRow
from solidus.runs.usecases.answers import moment, STATUS_LABELS
from solidus.runs.usecases.usage import summed


def usage_report(rows: Sequence[UsageRow], limit: int, offset: int, estimate_note: str) -> dict:
    """`rows` are every matching run, newest first. The page is bounded; the totals cover all of them."""
    return {
        "runs": [_run(row) for row in rows[offset:offset + limit]],
        "more": offset + limit < len(rows),
        "totals": {
            "all": _total(rows),
            "by_company": _totals_per("company", rows, lambda row: row.company),
            "by_kind": _totals_per("work", rows, _work),
        },
        "estimate_note": estimate_note,
    }


def _work(row: UsageRow) -> str:
    if row.kind == "single_agent" and row.agent:
        return f"{row.kind}/{row.agent}"
    return row.kind


def _run(row: UsageRow) -> dict:
    return {
        "run_id": row.run_id,
        "kind": row.kind,
        "work": _work(row),
        "company": row.company,
        "ran_at": moment(row.started_at or row.created_at),
        "finished_at": moment(row.finished_at),
        "status": row.status,
        "status_label": STATUS_LABELS[row.status],
        "usage": [asdict(each) for each in row.usage],
        "estimated_usd": round(row.estimated_usd, 2),
    }


def _total(rows: Sequence[UsageRow]) -> dict:
    return {
        "runs": len(rows),
        "usage": [asdict(each) for each in summed(each for row in rows for each in row.usage)],
        "estimated_usd": round(sum((row.estimated_usd for row in rows), 0.0), 2),
    }


def _totals_per(name: str, rows: Sequence[UsageRow], key: Callable[[UsageRow], str]) -> list[dict]:
    groups: dict[str, list[UsageRow]] = {}
    for row in rows:
        groups.setdefault(key(row), []).append(row)
    totals = [{name: group, **_total(grouped)} for group, grouped in groups.items()]
    return sorted(totals, key=lambda total: (-total["estimated_usd"], total[name]))
