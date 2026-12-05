from dataclasses import replace

from solidus.collection.usecases.context import ServiceContext

Journal = list[tuple[str, tuple]]


class _Recorded:
    def __init__(self, wrapped: object, journal: Journal, prefix: str = "") -> None:
        self._wrapped = wrapped
        self._journal = journal
        self._prefix = prefix

    def __getattr__(self, name: str):
        attribute = getattr(self._wrapped, name)
        if not callable(attribute):
            return attribute

        def recorded(*arguments, **keywords):
            self._journal.append((f"{self._prefix}{name}", arguments))
            return attribute(*arguments, **keywords)

        return recorded


class _RecordedStorage:
    def __init__(self, wrapped: object, journal: Journal) -> None:
        self._wrapped = wrapped
        self._journal = journal

    def open(self) -> _Recorded:
        return _Recorded(self._wrapped.open(), self._journal)

    def __getattr__(self, name: str):
        return getattr(self._wrapped, name)


def journaled(context: ServiceContext) -> tuple[ServiceContext, Journal]:
    journal: Journal = []
    fetched = "fetch:"
    return replace(
        context,
        storage=_RecordedStorage(context.storage, journal),
        sec=_Recorded(context.sec, journal, fetched),
        prices=_Recorded(context.prices, journal, fetched),
        web=_Recorded(context.web, journal, fetched),
    ), journal
