from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from research_data.domain.records import LineItemMapping

pytestmark = pytest.mark.postgres
TICKER = "SNAPTEST"


def mapping(expression):
    return LineItemMapping("revenue", expression, None, None, "agent")


def expressions(reader):
    return [each.expression for each in reader.mappings(TICKER)]


def read_the_mappings(storage):
    with closing(storage.open_read_only()) as reader:
        return expressions(reader)


def test_a_readers_transaction_sees_one_state_while_a_writer_commits(committing_storage):
    with closing(committing_storage.open()) as writer:
        writer.replace_mappings(TICKER, "revenue", [mapping("before")])
        try:
            with closing(committing_storage.open_read_only()) as reader, reader.transaction():
                assert expressions(reader) == ["before"]
                writer.replace_mappings(TICKER, "revenue", [mapping("after")])
                assert expressions(reader) == ["before"]
            with closing(committing_storage.open_read_only()) as reader:
                assert expressions(reader) == ["after"]
        finally:
            writer.replace_mappings(TICKER, "revenue", [])


def test_a_reader_does_not_wait_for_a_writer_that_holds_the_company(committing_storage):
    with ThreadPoolExecutor(max_workers=1) as pool, closing(committing_storage.open()) as writer:
        writer.replace_mappings(TICKER, "revenue", [mapping("before")])
        try:
            with writer.transaction():
                writer.lock_company(TICKER)
                writer.replace_mappings(TICKER, "revenue", [mapping("after")])
                assert pool.submit(read_the_mappings, committing_storage).result(timeout=5) == ["before"]
            assert read_the_mappings(committing_storage) == ["after"]
        finally:
            writer.replace_mappings(TICKER, "revenue", [])
