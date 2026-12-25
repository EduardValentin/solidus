from contextlib import closing
from datetime import UTC, datetime

import pytest

from fakes import InMemoryStorage
from support.panel_figures import MINI


@pytest.fixture
def storage() -> InMemoryStorage:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(MINI, datetime(2026, 12, 6, tzinfo=UTC))
    return storage
