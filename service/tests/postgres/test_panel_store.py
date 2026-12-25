import psycopg
import pytest
from psycopg.types.json import Jsonb

from port_contracts.panel_store import *  # noqa: F401,F403
from postgres.conftest import OneConnection
from solidus.panels.ports.facade import LayoutTemplate, PanelOverride, StoredPanel
from solidus.panels.usecases.facade import seed_standard_panels
from solidus.storage.postgres.panel_store import PostgresPanelStore

pytestmark = pytest.mark.postgres


class SeededPanelStore(PostgresPanelStore):
    def __init__(self, connection) -> None:
        super().__init__(OneConnection(connection))
        self._connection = connection

    def add_template(self, name: str) -> LayoutTemplate:
        self._connection.execute("INSERT INTO layout_template (name) VALUES (%s)", (name,))
        return self.template_named(name)

    def remove_template(self, template_id: int) -> None:
        self._connection.execute("DELETE FROM layout_template WHERE id = %s", (template_id,))

    def follow(self, company: str, template_id: int) -> None:
        self._connection.execute("INSERT INTO company_layout (company, template_id) VALUES (%s, %s)",
                                 (company, template_id))

    def override(self, override: PanelOverride) -> None:
        at = override.position
        self._connection.execute(
            "INSERT INTO panel_override (company, panel_id, x, y, w, h, title, hidden) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (override.company, override.panel_id, *((at.x, at.y, at.w, at.h) if at else (None,) * 4),
             override.title, override.hidden))

    def put(self, panel: StoredPanel) -> None:
        at = panel.position
        try:
            with self._connection.transaction():
                self._connection.execute(
                    "INSERT INTO panel (template_id, company, key, type, title, x, y, w, h, description) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (panel.template_id, panel.company, panel.key, panel.description["type"],
                     panel.description["title"], at.x, at.y, at.w, at.h, Jsonb({})))
        except psycopg.errors.CheckViolation as error:
            raise ValueError(str(error)) from error


@pytest.fixture
def store(connection):
    for ticker in (ALFA, BRAV):  # noqa: F405
        connection.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES (%s, %s, %s, '--12-31')",
                           (ticker, ticker, ticker))
    return SeededPanelStore(connection)


def test_seeding_twice_adds_nothing(store):
    standard = store.default_template().id
    first = seed_standard_panels(store)
    seeded = store.panels_of_template(standard)

    assert seed_standard_panels(store) == []
    assert store.panels_of_template(standard) == seeded
    assert set(first) <= {panel.key for panel in seeded}
