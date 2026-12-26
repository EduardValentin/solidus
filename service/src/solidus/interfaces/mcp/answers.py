import logging
from collections.abc import Callable
from typing import Any

from solidus.collection.ports.facade import DatabaseBusy, SecUnavailable
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.kpis.ports.facade import KpiRefused
from solidus.panels.ports.facade import PanelNotFound, PanelRefused
from solidus.quarter_updates.ports.facade import CompanyNotLoaded
from solidus.research_items.ports.facade import DocumentRefused, ItemRefused
from solidus.kernel.facade import ProjectionRefused
from solidus.projections.ports.facade import NoProjection
from solidus.runs.ports.facade import OutsideRunScope, RunRefused, UnknownRun
from solidus.threads.ports.facade import ThreadRefused

logger = logging.getLogger(__name__)

Result = dict[str, Any]


def answer(tool: str, call: Callable[[], Result]) -> Result:
    try:
        return call()
    except (ItemRefused, DocumentRefused, PanelRefused, ProjectionRefused, RunRefused,
            KpiRefused, ThreadRefused) as error:
        return {"error": str(error), "reasons": list(error.reasons)}
    except (ValueError, DatabaseBusy, SecUnavailable, NotFound, LoadRefused, UnknownFigure, PanelNotFound,
            NoProjection, OutsideRunScope, UnknownRun, CompanyNotLoaded) as error:
        return {"error": str(error)}
    except Exception as error:
        logger.exception("the %s tool failed", tool)
        return {"error": f"internal error: {type(error).__name__}: {error}"}
