import logging
from collections.abc import Callable
from typing import Any

from fastapi.responses import JSONResponse

from solidus.collection.ports.facade import DatabaseBusy, SecUnavailable, UnknownTable
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.kpis.ports.facade import KpiRefused
from solidus.panels.ports.facade import PanelNotFound, PanelRefused
from solidus.quarter_updates.ports.facade import CompanyNotLoaded
from solidus.research_items.ports.facade import DocumentRefused, ItemRefused
from solidus.kernel.facade import ProjectionRefused
from solidus.projections.ports.facade import NoProjection
from solidus.runs.ports.facade import RunRefused, UnknownRun
from solidus.threads.ports.facade import ThreadRefused

logger = logging.getLogger(__name__)

Result = dict[str, Any]


def described(description: str) -> dict[str, str]:
    return {"summary": description.split("\n", 1)[0], "description": description}


def answer(operation: str, call: Callable[[], Result | list[Result]]) -> Result | list[Result] | JSONResponse:
    try:
        return call()
    except (UnknownTable, NotFound, UnknownFigure, PanelNotFound, NoProjection, UnknownRun,
            CompanyNotLoaded) as error:
        return JSONResponse({"error": str(error)}, status_code=404)
    except (ItemRefused, DocumentRefused, PanelRefused, ProjectionRefused, RunRefused,
            KpiRefused, ThreadRefused) as error:
        return JSONResponse({"error": str(error), "reasons": list(error.reasons)}, status_code=422)
    except LoadRefused as error:
        return JSONResponse({"error": str(error)}, status_code=422)
    except (DatabaseBusy, SecUnavailable) as error:
        return JSONResponse({"error": str(error)}, status_code=503)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except Exception as error:
        logger.exception("the %s operation failed", operation)
        return JSONResponse({"error": f"internal error: {type(error).__name__}: {error}"}, status_code=500)
