from collections.abc import Mapping
from types import MappingProxyType

from solidus.panels.ports.facade import Basis, PanelDescription
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.panel_rules import BUILT_TABLE

ANNUAL: Basis = "annual"
SWITCHES: Basis = "switches"
QUARTERLY: Basis = "quarterly"
TABLES_NOT_ANNUAL: Mapping[str, Basis] = MappingProxyType({
    "quarterly_results": QUARTERLY,
    "quarter_results": QUARTERLY,
    "income_statement_as_presented": "as_filed",
    "balance_sheet_as_presented": "as_filed",
    "cash_flow_as_presented": "as_filed",
    "insider_transactions": "trades",
})


def basis_of(panel: PanelDescription, held: HeldFigures) -> Basis:
    """What the periods of a panel are: those of the page's switch, or its own whatever the switch says."""
    if panel.type == BUILT_TABLE:
        return TABLES_NOT_ANNUAL.get(panel.table, ANNUAL)
    if any(spec.period_type is None and held.has(spec, "Q") for spec in panel.series):
        return SWITCHES
    return QUARTERLY if any(spec.period_type not in (None, "FY") for spec in panel.series) else ANNUAL
