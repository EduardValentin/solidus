import json
import logging
import signal
import sys
import threading

from solidus.app.config import (
    agent_runtime,
    allowed_hosts,
    api_host,
    base_path,
    ConfigError,
    frontend_dir,
    refuse_a_billed_key,
    refuse_a_missing_credential,
    run_id_header,
)
from solidus.app.runtime import build_operations, build_run_scope, build_worker_lanes, migrate_database

MODES = ("api", "worker", "migrate", "openapi")
API_PORT = 8321


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in MODES:
        print(f"usage: python -m solidus.app {{{'|'.join(MODES)}}}", file=sys.stderr)
        return 2
    if argv[0] == "migrate":
        return _migrate()
    if argv[0] == "openapi":
        return _print_openapi()
    if argv[0] == "worker":
        return _serve_worker()
    return _serve_api()


def _migrate() -> int:
    try:
        names = migrate_database()
    except ConfigError as error:
        return _refuse(error)
    for name in names:
        print(f"applied {name}")
    if not names:
        print("nothing to apply")
    return 0


class _NoOperations:
    """Stands in for the operations where the app is only described, so no setting is read."""

    def __getattr__(self, area: str) -> None:
        return None


def _print_openapi() -> int:
    from solidus.interfaces.http.facade import build_app

    print(json.dumps(build_app(_NoOperations()).openapi(), indent=2))
    return 0


def _serve_api() -> int:
    import uvicorn

    from solidus.interfaces.http.facade import build_app
    from solidus.interfaces.mcp.facade import build_tool_endpoint

    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    try:
        refuse_a_billed_key()
        path = base_path()
        frontend = frontend_dir()
        # Reads every setting and opens no connection, so a bad one stops the start before the schema changes
        operations = build_operations()
        tool_endpoint = build_tool_endpoint(operations, build_run_scope(), run_id_header())
        for name in migrate_database():
            logging.getLogger(__name__).info("applied %s", name)
    except (ConfigError, ValueError) as error:
        return _refuse(error)
    app = build_app(operations, allowed_hosts(), tool_endpoint=tool_endpoint, base_path=path, frontend_dir=frontend)
    uvicorn.run(app, host=api_host(), port=API_PORT)
    return 0


def _serve_worker() -> int:
    from solidus.interfaces.worker.facade import run_worker

    try:
        agent_runtime()
        refuse_a_billed_key()
        refuse_a_missing_credential()
        lanes = build_worker_lanes()
    except (ConfigError, ValueError) as error:
        return _refuse(error)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    stop = threading.Event()
    for stop_signal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(stop_signal, lambda number, frame: stop.set())
    run_worker(lanes, stop)
    return 0


def _refuse(error: Exception) -> int:
    print(f"research-data cannot start: {error}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
