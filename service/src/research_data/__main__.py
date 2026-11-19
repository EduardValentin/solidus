import logging
import sys

from research_data.config import ConfigError
from research_data.usecases.runtime import build_context

MODES = ("mcp", "api")


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in MODES:
        print(f"usage: python -m research_data {{{'|'.join(MODES)}}}", file=sys.stderr)
        return 2
    if argv[0] == "mcp":
        return _serve_mcp()
    print(f"{argv[0]} mode is not wired yet", file=sys.stderr)
    return 0


def _serve_mcp() -> int:
    from research_data.interfaces.mcp_server import build_server

    try:
        context = build_context()
    except (ConfigError, ValueError) as error:
        print(f"research-data cannot start: {error}", file=sys.stderr)
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    build_server(context).run("stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
