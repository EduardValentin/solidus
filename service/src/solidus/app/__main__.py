import logging
import signal
import sys
import threading

from solidus.app.config import api_host, ConfigError
from solidus.app.runtime import build_operations, build_worker_lanes, migrate_database
from solidus.collection.ports.facade import CollectionOperations

MODES = ("mcp", "api", "worker", "migrate")
API_PORT = 8321


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in MODES:
        print(f"usage: python -m solidus.app {{{'|'.join(MODES)}}}", file=sys.stderr)
        return 2
    if argv[0] == "mcp":
        return _serve_mcp()
    if argv[0] == "migrate":
        return _migrate()
    if argv[0] == "worker":
        return _serve_worker()
    return _serve_api()


def _migrate() -> int:
    try:
        names = migrate_database()
    except ConfigError as error:
        print(f"research-data cannot start: {error}", file=sys.stderr)
        return 2
    for name in names:
        print(f"applied {name}")
    if not names:
        print("nothing to apply")
    return 0


def _serve_mcp() -> int:
    from solidus.interfaces.mcp.facade import build_server

    operations = _operations()
    if operations is None:
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    build_server(operations).run("stdio")
    return 0


def _serve_api() -> int:
    import uvicorn

    from solidus.interfaces.http.facade import build_app

    operations = _operations()
    if operations is None:
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    uvicorn.run(build_app(operations), host=api_host(), port=API_PORT)
    return 0


def _serve_worker() -> int:
    from solidus.interfaces.worker.facade import run_worker

    try:
        lanes = build_worker_lanes()
    except (ConfigError, ValueError) as error:
        print(f"research-data cannot start: {error}", file=sys.stderr)
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    stop = threading.Event()
    for stop_signal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(stop_signal, lambda number, frame: stop.set())
    run_worker(lanes, stop)
    return 0


def _operations() -> CollectionOperations | None:
    try:
        return build_operations()
    except (ConfigError, ValueError) as error:
        print(f"research-data cannot start: {error}", file=sys.stderr)
        return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
