from datetime import datetime, timedelta, timezone

from solidus.kernel.facade import projection_refusals, VerdictInputs

SETTLED_AT = datetime(2026, 12, 21, 1, 0, tzinfo=timezone(timedelta(hours=3)))


def inputs(state, settled_at=None):
    return VerdictInputs(state, None, settled_at, SETTLED_AT, {})


def test_a_settled_projection_is_not_refused():
    assert projection_refusals("NKE", inputs("settled", SETTLED_AT)) == []


def test_a_company_without_a_projection_is_refused():
    assert projection_refusals("NKE", None) == ["NKE has no projection; propose and settle one first"]


def test_a_projection_never_settled_is_refused():
    assert projection_refusals("NKE", inputs("proposed")) == [
        "NKE's projection is not settled; settle it with the company's assistant first"
    ]


def test_a_projection_changed_after_settling_is_refused_with_the_utc_day_it_was_settled():
    assert projection_refusals("NKE", inputs("changed_since_settled", SETTLED_AT)) == [
        "NKE's projection was changed after it was settled on 2026-12-20; settle it again first"
    ]
