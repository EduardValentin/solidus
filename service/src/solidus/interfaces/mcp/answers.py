import logging
import sys
import threading
from collections.abc import Callable
from contextlib import redirect_stdout
from typing import Any

from solidus.collection.ports.facade import DatabaseBusy, SecUnavailable
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.panels.ports.facade import PanelNotFound, PanelRefused

logger = logging.getLogger(__name__)

# stdio calls share one output stream, so they are answered one at a time
output_lock = threading.Lock()

Result = dict[str, Any]


def answer(tool: str, call: Callable[[], Result]) -> Result:
    try:
        with output_lock, redirect_stdout(sys.stderr):
            return call()
    except PanelRefused as error:
        return {"error": str(error), "reasons": list(error.reasons)}
    except (ValueError, DatabaseBusy, SecUnavailable, NotFound, LoadRefused, UnknownFigure, PanelNotFound) as error:
        return {"error": str(error)}
    except Exception as error:
        logger.exception("the %s tool failed", tool)
        return {"error": f"internal error: {type(error).__name__}: {error}"}
