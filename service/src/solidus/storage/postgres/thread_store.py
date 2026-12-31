from __future__ import annotations

from psycopg.types.json import Jsonb
from psycopg.rows import class_row

from solidus.storage.postgres.connection import ConnectionSource
from solidus.threads.ports.facade import Message, QuestionScope

ADD = ("INSERT INTO thread_message (company, text, question_id, run_id, scope) "
       "VALUES (%s, %s, %s, %s, %s) RETURNING *")
SENT_AGAIN = "UPDATE thread_message SET run_id = %s, sent_at = now() WHERE id = %s RETURNING *"
MESSAGES = "SELECT * FROM thread_message WHERE company = %s ORDER BY id"


class PostgresThreadStore:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections

    def _rows(self, query: str, parameters: tuple) -> list[Message]:
        connection = self._connections.checkout()
        try:
            with connection.cursor(row_factory=class_row(Message)) as cursor:
                return cursor.execute(query, parameters).fetchall()
        finally:
            self._connections.give_back(connection)

    def add(self, company: str, text: str, question_id: int | None, run_id: int,
            scope: QuestionScope = "company") -> Message:
        return self._rows(ADD, (company, text, question_id, run_id, scope))[0]

    def sent_again(self, message_id: int, run_id: int) -> Message:
        return self._rows(SENT_AGAIN, (run_id, message_id))[0]

    def messages(self, company: str) -> list[Message]:
        return self._rows(MESSAGES, (company,))

    def edits(self, company: str) -> list[dict]:
        connection = self._connections.checkout()
        try:
            rows = connection.execute("SELECT change FROM reading_edit WHERE company = %s ORDER BY revision",
                                      (company,)).fetchall()
            return [row[0] for row in rows]
        finally:
            self._connections.give_back(connection)

    def append_edit(self, company: str, revision: int, change: dict) -> bool:
        connection = self._connections.checkout()
        try:
            return connection.execute(
                "INSERT INTO reading_edit (company, revision, change) SELECT %s, %s, %s "
                "WHERE (SELECT coalesce(max(revision), 0) FROM reading_edit WHERE company = %s) = %s "
                "ON CONFLICT DO NOTHING", (company, revision + 1, Jsonb(change), company, revision)).rowcount == 1
        finally:
            self._connections.give_back(connection)
