import logging
import sys

from research_data.config import ConfigError
from research_data.usecases.context import ServiceContext
from research_data.usecases.runtime import build_context

MODES = ("mcp", "api")
API_HOST = "0.0.0.0"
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

    context = _context()
    if context is None:
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    build_server(context).run("stdio")
    return 0


def _serve_api() -> int:
    import uvicorn

    from research_data.interfaces.http_api import build_app

    context = _context()
    if context is None:
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    uvicorn.run(build_app(context), host=API_HOST, port=API_PORT)
    return 0


def _context() -> ServiceContext | None:
    try:
        return build_context()
    except (ConfigError, ValueError) as error:
        print(f"research-data cannot start: {error}", file=sys.stderr)
        return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
