import sys

MODES = ("mcp", "api")


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in MODES:
        print(f"usage: python -m research_data {{{'|'.join(MODES)}}}", file=sys.stderr)
        return 2
    print(f"{argv[0]} mode is not wired yet", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
