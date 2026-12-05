from pathlib import PurePosixPath


class InMemoryWorkspaceFiles:
    def __init__(self, fail_on_save: int | None = None) -> None:
        self.files: dict[str, bytes] = {}
        self.fail_on_save = fail_on_save
        self.saves = 0

    def save(self, path: str, text: str) -> None:
        self.saves += 1
        if self.saves == self.fail_on_save:
            raise OSError(28, "No space left on device")
        self.files[path] = text.encode("utf-8")

    def read(self, path: str) -> bytes:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def size(self, path: str) -> int | None:
        return len(self.files[path]) if path in self.files else None

    def resolved(self, path: str) -> str | None:
        parts = PurePosixPath(path).parts
        return None if path.startswith("/") or ".." in parts else PurePosixPath(*parts).as_posix()
