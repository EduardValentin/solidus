from collections.abc import Mapping, Sequence

from solidus.kernel.facade import SegmentFigure

BREAKDOWN_AXES: Mapping[str, str] = {
    "segments": "StatementBusinessSegmentsAxis",
    "regions": "StatementGeographicalAxis",
    "products": "ProductOrServiceAxis",
    "channels": "ContractWithCustomerSalesChannelAxis",
}
CONCENTRATION_AXES = {"srt:MajorCustomersAxis", "us-gaap:ConcentrationRiskByBenchmarkAxis"}
BREAKDOWN_TOLERANCE = 0.001


def axis_name(axis: str) -> str:
    namespace, _, name = axis.partition(":")
    return name if namespace in ("us-gaap", "srt") else ""


def reconciles(amount: float, total: float) -> bool:
    return abs(amount - total) <= BREAKDOWN_TOLERANCE * abs(total)


def member_groups(rows: Sequence[SegmentFigure], axis: str) -> dict[tuple, dict[tuple[str, ...], str]]:
    groups = {}
    for figure in rows:
        varying = [d for d in figure.dimensions if axis_name(d[0]) == axis]
        if len(varying) != 1:
            continue
        fixed = tuple(sorted((a, m) for a, m, _ in figure.dimensions if a != varying[0][0]))
        if any(axis_name(a) not in BREAKDOWN_AXES.values() for a, _ in fixed):
            continue
        tags = tuple(sorted(m for _, m, _ in figure.dimensions))
        if len(set(tags)) == len(tags):
            groups.setdefault(fixed, {})[tags] = varying[0][2]
    return groups


def nested_products(rows: Sequence[SegmentFigure], total: float | None) -> dict[tuple[str, ...], str]:
    segments = {}
    children = {}
    for row in rows:
        dimensions = {axis_name(axis): (tag, label) for axis, tag, label in row.dimensions}
        segment = dimensions.get(BREAKDOWN_AXES["segments"])
        product = dimensions.get(BREAKDOWN_AXES["products"])
        if not segment and not product:
            continue
        if not segment or len(row.dimensions) != (2 if product else 1):
            return {}
        parent, label = segment
        if product:
            tag, caption = product
            if tag in children or tag == parent:
                return {}
            children[tag] = (parent, caption, row.value)
        elif parent in segments:
            return {}
        else:
            segments[parent] = (label, row.value)

    if not children or not total or not reconciles(sum(value for _, value in segments.values()), total):
        return {}
    selected = {}
    for tag, (parent, label, _) in children.items():
        if parent not in segments or tag in segments:
            return {}
        selected[tuple(sorted((parent, tag)))] = label
    for parent, (label, amount) in segments.items():
        parts = [value for key, _, value in children.values() if key == parent]
        if not parts:
            selected[(parent,)] = label
        elif len(parts) < 2 or not reconciles(sum(parts), amount):
            return {}
    return selected
