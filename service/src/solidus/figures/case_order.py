from collections.abc import Mapping
from itertools import combinations

from solidus.kernel.facade import PROJECTION_CASES, TreeProjection


def case_order_warnings(results: Mapping[str, TreeProjection]) -> list[str]:
    valued = [results[case] for case in PROJECTION_CASES if case in results]
    priced = [result for result in valued if result.share_price is not None]
    out_of_order = [
        f"the {lower.scenario} case ends FY{lower.years[-1].fiscal_year} at a higher share price "
        f"than the {higher.scenario} case"
        for higher, lower in combinations(priced, 2) if lower.share_price > higher.share_price
    ]
    at_a_loss = [
        f"the {result.scenario} case ends FY{result.years[-1].fiscal_year} with a loss, "
        "so it has no share price and no yearly return"
        for result in valued if result.share_price is None
    ]
    return out_of_order + at_a_loss
