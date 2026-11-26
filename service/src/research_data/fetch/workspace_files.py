import os
import stat
import tempfile
from pathlib import Path

DEFAULT_FILE_MODE = 0o644


class DiskWorkspaceFiles:
    def __init__(self, root: Path) -> None:
        self._root = root

    def save(self, path: str, text: str) -> None:
        target = self._root / path
        mode = stat.S_IMODE(target.stat().st_mode) if target.is_file() else DEFAULT_FILE_MODE
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".partial")
        draft = Path(name)
        try:
            with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as file:
                file.write(text)
            os.chmod(draft, mode)
            draft.replace(target)
        finally:
            draft.unlink(missing_ok=True)

    def read(self, path: str) -> bytes:
        target = self._root / path
        if not target.is_file():
            raise FileNotFoundError(path)
        return target.read_bytes()

    def size(self, path: str) -> int | None:
        try:
            target = self._root / path
            return target.stat().st_size if target.is_file() else None
        except OSError:
            return None

    def resolved(self, path: str) -> str | None:
        try:
            return (self._root / path).resolve().relative_to(self._root.resolve()).as_posix()
        except (OSError, ValueError):
            return None

    def files_under(self, folder: str, suffix: str) -> list[str]:
        root = self._root / folder
        return sorted(path.relative_to(self._root).as_posix() for path in root.rglob(f"*{suffix}") if path.is_file())
