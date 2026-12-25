from collections.abc import Sequence


def yoy_growth(values: Sequence[float | None], year_before: Sequence[float | None]) -> list[float | None]:
    return [
        None if value is None or earlier is None or earlier <= 0 else (value - earlier) * 100 / earlier
        for value, earlier in zip(values, year_before, strict=True)
    ]


def share_of_total(all_series: Sequence[Sequence[float | None]]) -> list[list[float | None]]:
    totals = [None if None in period else sum(period) for period in zip(*all_series, strict=True)]
    return [
        [None if not total else value * 100 / total for value, total in zip(series, totals)]
        for series in all_series
    ]


def index_100(values: Sequence[float | None]) -> list[float | None]:
    first = next((value for value in values if value is not None), None)
    return [None if value is None or not first else value * 100 / first for value in values]
