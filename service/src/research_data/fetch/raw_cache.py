import hashlib
import os
import tempfile
import time
from datetime import timedelta
from pathlib import Path

CACHE_FILE_MODE = 0o644


class RawCache:
    def __init__(self, root: Path) -> None:
        self._root = root

    def path_for(self, key: str) -> Path:
        return self._root / hashlib.sha256(key.encode()).hexdigest()

    def get(self, key: str, max_age: timedelta | None) -> bytes | None:
        path = self.path_for(key)
        if not path.exists():
            return None
        if max_age is not None and time.time() - path.stat().st_mtime > max_age.total_seconds():
            return None
        return path.read_bytes()

    def put(self, key: str, body: bytes) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        partial = tempfile.NamedTemporaryFile(dir=self._root, delete=False)
        try:
            with partial:
                partial.write(body)
            os.chmod(partial.name, CACHE_FILE_MODE)
            os.replace(partial.name, self.path_for(key))
        except BaseException:
            os.unlink(partial.name)
            raise
