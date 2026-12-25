import logging
from collections.abc import Callable
from typing import Any

from solidus.collection.ports.facade import DatabaseBusy, SecUnavailable
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.figure_addresses.ports.facade import UnknownFigure

logger = logging.getLogger(__name__)

Result = dict[str, Any]


def answer(tool: str, call: Callable[[], Result]) -> Result:
    try:
        return call()
    except (ValueError, DatabaseBusy, SecUnavailable, NotFound, LoadRefused, UnknownFigure) as error:
        return {"error": str(error)}
    except Exception as error:
        logger.exception("the %s tool failed", tool)
        return {"error": f"internal error: {type(error).__name__}: {error}"}
