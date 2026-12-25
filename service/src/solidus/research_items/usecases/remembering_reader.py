from functools import cache

from solidus.collection.ports.facade import StoreReader


class RememberingReader:
    def __init__(self, reader: StoreReader) -> None:
        self._reader = reader

    def __getattr__(self, name: str) -> object:
        remembered = cache(getattr(self._reader, name))
        setattr(self, name, remembered)
        return remembered
