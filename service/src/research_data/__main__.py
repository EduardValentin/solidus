import logging
import sys

from research_data.config import ConfigError, api_host
from research_data.runtime import build_operations
from research_data.usecases.operations import CollectionOperations

MODES = ("mcp", "api")
API_PORT = 8321


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in MODES:
        print(f"usage: python -m research_data {{{'|'.join(MODES)}}}", file=sys.stderr)
        return 2
    if argv[0] == "mcp":
        return _serve_mcp()
    return _serve_api()


def _serve_mcp() -> int:
    from research_data.interfaces.mcp_server import build_server

    operations = _operations()
    if operations is None:
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    build_server(operations).run("stdio")
    return 0


def _serve_api() -> int:
    import uvicorn

    from research_data.interfaces.http_api import build_app

    operations = _operations()
    if operations is None:
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    uvicorn.run(build_app(operations), host=api_host(), port=API_PORT)
    return 0


def _operations() -> CollectionOperations | None:
    try:
        return build_operations()
    except (ConfigError, ValueError) as error:
        print(f"research-data cannot start: {error}", file=sys.stderr)
        return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
