from typing import Protocol

from solidus.collection.ports.facade import CollectionOperations
from solidus.companies.ports.facade import CompanyOperations


class Operations(Protocol):
    @property
    def collection(self) -> CollectionOperations: ...

    @property
    def companies(self) -> CompanyOperations: ...
