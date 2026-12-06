from typing import Protocol

from solidus.collection.ports.facade import CollectionOperations
from solidus.companies.ports.facade import CompanyOperations
from solidus.figure_addresses.ports.facade import FigureOperations


class Operations(Protocol):
    @property
    def collection(self) -> CollectionOperations: ...

    @property
    def companies(self) -> CompanyOperations: ...

    @property
    def figures(self) -> FigureOperations: ...
