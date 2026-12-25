import math
from typing import get_args, Literal

from solidus.kernel.facade import Better

TrackingStatus = Literal["ahead", "on_track", "behind", "no_data"]
TRACKING_STATUSES: tuple[TrackingStatus, ...] = get_args(TrackingStatus)
TOLERANCE_PCT = 5.0
TOLERANCE_POINTS = 1.0


def tolerance_of(assumed: float, unit: str) -> float:
    if assumed == 0:
        return 0.0
    return TOLERANCE_POINTS if unit == "percent" else abs(assumed) * TOLERANCE_PCT / 100


def tracking_status(assumed: float | None, reported: float | None, unit: str,
                    better: Better = "higher") -> TrackingStatus:
    if assumed is None or reported is None:
        return "no_data"
    gap, tolerance = abs(reported - assumed), tolerance_of(assumed, unit)
    if gap <= tolerance or math.isclose(gap, tolerance):
        return "on_track"
    return "ahead" if (reported > assumed) == (better == "higher") else "behind"
