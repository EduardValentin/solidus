from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Cursor
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from solidus.panels.ports.facade import (
    description_fields,
    LayoutTemplate,
    Level,
    PanelDescription,
    PanelNotFound,
    PanelOverride,
    StoredPanel,
    Tab,
)
from solidus.storage.postgres.connection import ConnectionSource

DEFAULT_TEMPLATE = "SELECT * FROM layout_template WHERE is_default"
TEMPLATES = "SELECT * FROM layout_template ORDER BY id"
TEMPLATE_BY_ID = "SELECT * FROM layout_template WHERE id = %s"
TEMPLATE_NAMED = "SELECT * FROM layout_template WHERE name = %s"
TEMPLATE_OF_COMPANY = ("SELECT layout_template.* FROM company_layout JOIN layout_template "
                       "ON layout_template.id = company_layout.template_id WHERE company_layout.company = %s")
CREATE_TEMPLATE = "INSERT INTO layout_template (name) VALUES (%s) RETURNING *"
RENAME_TEMPLATE = "UPDATE layout_template SET name = %s WHERE id = %s RETURNING id"
UNMARK_DEFAULT = "UPDATE layout_template SET is_default = false WHERE is_default"
MARK_DEFAULT = "UPDATE layout_template SET is_default = true WHERE id = %s RETURNING id"
RETURN_FOLLOWERS_TO_DEFAULT = "DELETE FROM company_layout WHERE template_id = %s"
DELETE_TEMPLATE = "DELETE FROM layout_template WHERE id = %s"
FOLLOW_TEMPLATE = """
    INSERT INTO company_layout (company, template_id) VALUES (%s, %s)
    ON CONFLICT (company) DO UPDATE SET template_id = EXCLUDED.template_id"""
FOLLOW_DEFAULT = "DELETE FROM company_layout WHERE company = %s"
FOLLOWERS = "SELECT company FROM company_layout WHERE template_id = %s ORDER BY company"
PANELS_OF_TEMPLATE = "SELECT * FROM panel WHERE template_id = %s ORDER BY id"
PANELS_OF_COMPANY = "SELECT * FROM panel WHERE company = %s ORDER BY id"
PANEL_BY_ID = "SELECT * FROM panel WHERE id = %s"
OVERRIDES_OF_COMPANY = "SELECT * FROM panel_override WHERE company = %s ORDER BY panel_id"
HIGHEST_PLACE_ON_THE_PAGE = """
    SELECT max(place) FROM (
        SELECT place FROM panel WHERE company = %(company)s
        UNION ALL
        SELECT place FROM panel_override WHERE company = %(company)s
        UNION ALL
        SELECT place FROM panel WHERE template_id = COALESCE(
            (SELECT template_id FROM company_layout WHERE company = %(company)s),
            (SELECT id FROM layout_template WHERE is_default))
    ) AS page"""
SAVE_COMPANY_PANEL = f"""
    INSERT INTO panel (company, key, type, title, description, place, level, tab)
    VALUES (%(company)s, %(key)s, %(type)s, %(title)s, %(description)s,
            COALESCE(({HIGHEST_PLACE_ON_THE_PAGE}), 0) + 1,
            COALESCE(%(level)s::text, (SELECT level FROM panel WHERE company = %(company)s AND key = %(key)s)),
            COALESCE(%(tab)s::text, (SELECT tab FROM panel WHERE company = %(company)s AND key = %(key)s)))
    ON CONFLICT (company, key) DO UPDATE SET type = EXCLUDED.type, title = EXCLUDED.title,
        description = EXCLUDED.description, level = EXCLUDED.level, tab = EXCLUDED.tab
    RETURNING *"""
SAVE_TEMPLATE_PANEL = """
    INSERT INTO panel (template_id, key, type, title, description, place, level, tab)
    VALUES (%(template_id)s, %(key)s, %(type)s, %(title)s, %(description)s, %(place)s,
            COALESCE(%(level)s::text, (SELECT level FROM panel WHERE template_id = %(template_id)s AND key = %(key)s)),
            COALESCE(%(tab)s::text, (SELECT tab FROM panel WHERE template_id = %(template_id)s AND key = %(key)s)))
    ON CONFLICT (template_id, key) DO UPDATE SET type = EXCLUDED.type, title = EXCLUDED.title,
        description = EXCLUDED.description, place = EXCLUDED.place, level = EXCLUDED.level, tab = EXCLUDED.tab
    RETURNING *"""
REPLACE_PANEL = """
    UPDATE panel SET type = %(type)s, title = %(title)s, description = %(description)s,
        level = COALESCE(%(level)s::text, level), tab = COALESCE(%(tab)s::text, tab)
    WHERE id = %(id)s RETURNING *"""
SET_LEVEL = "UPDATE panel SET level = %s WHERE id = %s AND company IS NOT NULL RETURNING id"
SET_TAB = "UPDATE panel SET tab = %s WHERE id = %s AND company IS NOT NULL RETURNING id"
PLACE_PANEL = "UPDATE panel SET place = %s WHERE id = %s AND company IS NOT NULL RETURNING id"
RENAME_PANEL = "UPDATE panel SET title = %s WHERE id = %s AND company IS NOT NULL RETURNING id"
ARRANGE_TEMPLATE_PANEL = """
    UPDATE panel SET place = %s, level = %s, tab = %s, title = %s
    WHERE id = %s AND template_id IS NOT NULL RETURNING id"""
SAVE_OVERRIDE = """
    INSERT INTO panel_override (company, panel_id, place, level, title, hidden, tab)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (company, panel_id) DO UPDATE SET place = EXCLUDED.place, level = EXCLUDED.level,
        title = EXCLUDED.title, hidden = EXCLUDED.hidden, tab = EXCLUDED.tab"""
DELETE_OVERRIDE = "DELETE FROM panel_override WHERE company = %s AND panel_id = %s"
DELETE_OVERRIDES_OUTSIDE = """
    DELETE FROM panel_override
    WHERE company = %s AND panel_id NOT IN (SELECT id FROM panel WHERE template_id = %s)"""
DELETE_PANEL = "DELETE FROM panel WHERE id = %s"
SEEDED_KEYS = "SELECT key FROM seeded_panel"
MARK_SEEDED = "INSERT INTO seeded_panel (key) VALUES (%s) ON CONFLICT DO NOTHING"


def _template(row: dict | None) -> LayoutTemplate | None:
    return None if row is None else LayoutTemplate(**row)


def _panel(row: dict | None) -> StoredPanel | None:
    if row is None:
        return None
    description = {"type": row["type"], "title": row["title"], **row["description"]}
    return StoredPanel(row["id"], row["template_id"], row["company"], row["key"], row["place"], row["level"],
                       row["tab"], description)


def _override(row: dict) -> PanelOverride:
    return PanelOverride(row["company"], row["panel_id"], row["place"], row["level"], row["title"], row["hidden"],
                         row["tab"])


def _columns(panel: PanelDescription) -> dict:
    description = description_fields(panel)
    return {"key": panel.key, "type": description.pop("type"), "title": description.pop("title"),
            "level": panel.level, "tab": panel.tab, "description": Jsonb(description)}


class PostgresPanelStore:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections

    @contextmanager
    def _cursor(self) -> Iterator[Cursor[dict]]:
        connection = self._connections.checkout()
        try:
            with connection.cursor(row_factory=dict_row) as cursor:
                yield cursor
        finally:
            self._connections.give_back(connection)

    def _one(self, query: str, parameters: tuple | dict = ()) -> dict | None:
        with self._cursor() as cursor:
            return cursor.execute(query, parameters).fetchone()

    def _all(self, query: str, parameters: tuple = ()) -> list[dict]:
        with self._cursor() as cursor:
            return cursor.execute(query, parameters).fetchall()

    def _run(self, query: str, parameters: tuple) -> None:
        with self._cursor() as cursor:
            cursor.execute(query, parameters)

    def default_template(self) -> LayoutTemplate:
        return _template(self._one(DEFAULT_TEMPLATE))

    def templates(self) -> list[LayoutTemplate]:
        return [_template(row) for row in self._all(TEMPLATES)]

    def template(self, template_id: int) -> LayoutTemplate | None:
        return _template(self._one(TEMPLATE_BY_ID, (template_id,)))

    def template_named(self, name: str) -> LayoutTemplate | None:
        return _template(self._one(TEMPLATE_NAMED, (name,)))

    def template_of(self, company: str) -> LayoutTemplate:
        return _template(self._one(TEMPLATE_OF_COMPANY, (company,))) or self.default_template()

    def create_template(self, name: str) -> LayoutTemplate:
        return _template(self._one(CREATE_TEMPLATE, (name,)))

    def rename_template(self, template_id: int, name: str) -> None:
        if self._one(RENAME_TEMPLATE, (name, template_id)) is None:
            raise PanelNotFound(f"no layout template {template_id}")

    def make_default(self, template_id: int) -> None:
        with self._cursor() as cursor, cursor.connection.transaction():
            cursor.execute(UNMARK_DEFAULT)
            if cursor.execute(MARK_DEFAULT, (template_id,)).fetchone() is None:
                raise PanelNotFound(f"no layout template {template_id}")

    def delete_template(self, template_id: int) -> None:
        with self._cursor() as cursor, cursor.connection.transaction():
            cursor.execute(RETURN_FOLLOWERS_TO_DEFAULT, (template_id,))
            cursor.execute(DELETE_TEMPLATE, (template_id,))

    def follow_template(self, company: str, template_id: int | None) -> None:
        if template_id is None:
            self._run(FOLLOW_DEFAULT, (company,))
        else:
            self._run(FOLLOW_TEMPLATE, (company, template_id))

    def followers(self, template_id: int) -> list[str]:
        return [row["company"] for row in self._all(FOLLOWERS, (template_id,))]

    def panels_of_template(self, template_id: int) -> list[StoredPanel]:
        return [_panel(row) for row in self._all(PANELS_OF_TEMPLATE, (template_id,))]

    def panels_of_company(self, company: str) -> list[StoredPanel]:
        return [_panel(row) for row in self._all(PANELS_OF_COMPANY, (company,))]

    def panel(self, panel_id: int) -> StoredPanel | None:
        return _panel(self._one(PANEL_BY_ID, (panel_id,)))

    def overrides(self, company: str) -> list[PanelOverride]:
        return [_override(row) for row in self._all(OVERRIDES_OF_COMPANY, (company,))]

    def save_company_panel(self, company: str, panel: PanelDescription) -> StoredPanel:
        return _panel(self._one(SAVE_COMPANY_PANEL, {"company": company} | _columns(panel)))

    def save_template_panel(self, template_id: int, panel: PanelDescription, place: int) -> StoredPanel:
        parameters = {"template_id": template_id, "place": place} | _columns(panel)
        return _panel(self._one(SAVE_TEMPLATE_PANEL, parameters))

    def replace_panel(self, panel_id: int, panel: PanelDescription) -> StoredPanel:
        replaced = _panel(self._one(REPLACE_PANEL, {"id": panel_id} | _columns(panel)))
        if replaced is None:
            raise PanelNotFound(f"no panel {panel_id}")
        return replaced

    def set_level(self, panel_id: int, level: Level) -> None:
        self._change_company_panel(SET_LEVEL, level, panel_id)

    def set_tab(self, panel_id: int, tab: Tab) -> None:
        self._change_company_panel(SET_TAB, tab, panel_id)

    def place_panel(self, panel_id: int, place: int) -> None:
        self._change_company_panel(PLACE_PANEL, place, panel_id)

    def rename_panel(self, panel_id: int, title: str) -> None:
        self._change_company_panel(RENAME_PANEL, title, panel_id)

    def _change_company_panel(self, query: str, value: str | int, panel_id: int) -> None:
        if self._one(query, (value, panel_id)) is None:
            raise PanelNotFound(f"no company panel {panel_id}")

    def arrange_template_panel(self, panel_id: int, *, place: int, level: Level, tab: Tab, title: str) -> None:
        if self._one(ARRANGE_TEMPLATE_PANEL, (place, level, tab, title, panel_id)) is None:
            raise PanelNotFound(f"no template panel {panel_id}")

    def save_override(self, override: PanelOverride) -> None:
        self._run(SAVE_OVERRIDE, (override.company, override.panel_id, override.place, override.level,
                                  override.title, override.hidden, override.tab))

    def delete_override(self, company: str, panel_id: int) -> None:
        self._run(DELETE_OVERRIDE, (company, panel_id))

    def delete_overrides_outside(self, company: str, template_id: int) -> None:
        self._run(DELETE_OVERRIDES_OUTSIDE, (company, template_id))

    def delete_panel(self, panel_id: int) -> None:
        self._run(DELETE_PANEL, (panel_id,))

    def seeded_keys(self) -> set[str]:
        return {row["key"] for row in self._all(SEEDED_KEYS)}

    def mark_seeded(self, key: str) -> None:
        self._run(MARK_SEEDED, (key,))
