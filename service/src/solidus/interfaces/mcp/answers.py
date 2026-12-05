import logging
import sys
from collections.abc import Callable
from contextlib import redirect_stdout
from typing import Any

from solidus.interfaces.wire.facade import use_case_lock
from solidus.collection.ports.facade import DatabaseBusy, SchemaMismatch

logger = logging.getLogger(__name__)

Result = dict[str, Any]


def answer(tool: str, call: Callable[[], Result]) -> Result:
    try:
        with use_case_lock, redirect_stdout(sys.stderr):
            return call()
    except (ValueError, SchemaMismatch, DatabaseBusy) as error:
        return {"error": str(error)}
    except Exception as error:
        logger.exception("the %s tool failed", tool)
        return {"error": f"internal error: {type(error).__name__}: {error}"}
