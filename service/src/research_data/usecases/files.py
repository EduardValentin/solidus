import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def written_beside(path: Path, text: str, mode: int) -> Iterator[Path]:
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".partial")
    draft = Path(name)
    try:
        with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as file:
            file.write(text)
        os.chmod(draft, mode)
        yield draft
    finally:
        draft.unlink(missing_ok=True)


def replace_with(path: Path, text: str, mode: int) -> None:
    with written_beside(path, text, mode) as draft:
        draft.replace(path)
