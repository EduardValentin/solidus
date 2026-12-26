from typing import Literal

VERDICT_JUDGMENTS = ("passes", "fails")


def conclusion(business_fundamentals: str, management: str) -> Literal["investable", "uninvestable"]:
    judgments = (business_fundamentals, management)
    for judgment in judgments:
        if judgment not in VERDICT_JUDGMENTS:
            raise ValueError(f"{judgment!r} is not a judgment; use passes or fails")
    return "investable" if judgments == ("passes", "passes") else "uninvestable"
