import logging
from collections.abc import Callable
from typing import Any

from fastapi.responses import JSONResponse

from solidus.interfaces.wire.facade import use_case_lock
from solidus.collection.ports.facade import DatabaseBusy, SchemaMismatch, UnknownTable

logger = logging.getLogger(__name__)

Result = dict[str, Any]


def answer(operation: str, call: Callable[[], Result]) -> Result | JSONResponse:
    with use_case_lock:
        return read(operation, call)


def read(operation: str, call: Callable[[], Result]) -> Result | JSONResponse:
    try:
        return call()
    except UnknownTable as error:
        return JSONResponse({"error": str(error)}, status_code=404)
    except SchemaMismatch as error:
        return JSONResponse({"error": str(error)}, status_code=409)
    except DatabaseBusy as error:
        return JSONResponse({"error": str(error)}, status_code=503)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except Exception as error:
        logger.exception("the %s operation failed", operation)
        return JSONResponse({"error": f"internal error: {type(error).__name__}: {error}"}, status_code=500)
