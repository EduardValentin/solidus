import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[2] / "src" / "research_data"
ALLOWED = {
    "domain": {"domain"},
    "fetch": {"domain", "fetch"},
    "parse": {"domain", "parse"},
    "aggregate": {"domain", "aggregate"},
    "reports": {"domain", "aggregate", "reports"},
    "store": {"domain", "store"},
    "usecases": {"domain", "parse", "aggregate", "reports", "usecases"},
    "interfaces": {"domain", "portfolio", "interfaces"},
    "portfolio": {"domain", "portfolio"},
}
PORTS = "research_data.usecases.ports"
OPERATIONS = "research_data.usecases.operations"
ERRORS = "research_data.usecases.errors"
NAME_LIST_READER = "descriptions.py"
MODULES_ALLOWED_TO = {layer: set() for layer in ALLOWED} | {
    "fetch": {PORTS}, "store": {PORTS, ERRORS}, "interfaces": {OPERATIONS, ERRORS}}
DISK_MODULES = frozenset({"os", "shutil", "tempfile"})


def _imports(source: str, package: str) -> list[tuple[str, tuple[str, ...]]]:
    parts = package.split(".")
    imported = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            base = parts[:len(parts) - (node.level - 1)] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            if node.module is None or module == "research_data":
                imported.extend((f"{module}.{alias.name}", ()) for alias in node.names)
            elif module.startswith("research_data."):
                imported.append((module, tuple(alias.name for alias in node.names)))
        elif isinstance(node, ast.Import):
            imported.extend((alias.name, ()) for alias in node.names if alias.name.startswith("research_data"))
    return imported


def _package_of(path: Path) -> str:
    return ".".join(path.parent.relative_to(PACKAGE.parent).parts)


def _layer(module: str) -> str:
    return module.split(".")[1]


def _breaks(layer: str, module: str, importer: str = "") -> bool:
    if importer == NAME_LIST_READER and _layer(module) == "usecases":
        return False
    named = any(module == allowed or module.startswith(f"{allowed}.") for allowed in MODULES_ALLOWED_TO[layer])
    return _layer(module) not in ALLOWED[layer] and not named


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_each_layer_imports_only_the_layers_below_it(layer):
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted((PACKAGE / layer).rglob("*.py"))
        for module, _ in _imports(path.read_text(), _package_of(path))
        if _breaks(layer, module, path.name)
    ]
    assert breaks == []


def test_only_the_startup_code_reads_the_configuration():
    startup = {"research_data.config", "research_data.runtime"}
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted(PACKAGE.rglob("*.py"))
        if path.parent != PACKAGE
        for module, _ in _imports(path.read_text(), _package_of(path))
        if module in startup
    ]
    assert breaks == []


def _raw_table_users() -> list[str]:
    return [
        path.name
        for path in sorted((PACKAGE / "usecases").rglob("*.py"))
        if any(isinstance(node, ast.Attribute) and node.attr == "raw_tables"
               for node in ast.walk(ast.parse(path.read_text())))
    ]


def _disk_imports(source: str) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names if alias.name.split(".")[0] in DISK_MODULES)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.extend(_disk_names_from(node))
    return found


def _disk_names_from(node: ast.ImportFrom) -> list[str]:
    if node.module in DISK_MODULES:
        return [node.module]
    if node.module == "pathlib":
        return [f"pathlib.{alias.name}" for alias in node.names if alias.name == "Path"]
    return []


def test_no_use_case_touches_the_disk_except_through_the_file_interface():
    breaks = [
        f"{path.name} imports {module}"
        for path in sorted((PACKAGE / "usecases").rglob("*.py"))
        for module in _disk_imports(path.read_text())
    ]
    assert breaks == []


PROPOSAL_MODULES = ("mappings.py", "breakdowns.py", "declarations.py")


def test_the_proposal_use_cases_do_not_import_the_collection_use_case():
    breaks = [
        f"{name} imports {module}"
        for name in PROPOSAL_MODULES
        for module, _ in _imports((PACKAGE / "usecases" / name).read_text(), "research_data.usecases")
        if module == "research_data.usecases.collect_company"
    ]
    assert breaks == []


def test_a_proposal_module_importing_the_collection_use_case_is_seen():
    source = "from research_data.usecases.collect_company import CollectionFailed\n"
    assert [m for m, _ in _imports(source, "research_data.usecases")] == ["research_data.usecases.collect_company"]


def test_only_the_data_reader_uses_the_raw_tables():
    assert _raw_table_users() == ["read.py"]


def test_every_disk_import_form_is_seen():
    source = "import os\nimport shutil as s\nfrom pathlib import Path, PurePosixPath\nfrom tempfile import mkstemp\n"
    assert sorted(_disk_imports(source)) == ["os", "pathlib.Path", "shutil", "tempfile"]


def test_a_dotted_import_of_a_disk_module_is_seen():
    assert _disk_imports("import os.path\nimport tempfile.helpers as helpers\n") == ["os.path", "tempfile.helpers"]


def test_the_fetch_layer_names_the_ports_module_and_the_store_layer_the_ports_and_errors_modules():
    assert MODULES_ALLOWED_TO["fetch"] == {PORTS}
    assert MODULES_ALLOWED_TO["store"] == {PORTS, ERRORS}


def test_report_tables_and_citations_live_in_the_reports_package():
    assert (PACKAGE / "reports" / "tables").is_dir()
    assert (PACKAGE / "reports" / "citations.py").is_file()
    assert not (PACKAGE / "aggregate" / "tables").exists()
    assert not (PACKAGE / "aggregate" / "citations.py").exists()


def test_an_import_from_aggregate_into_reports_is_a_break():
    source = "from research_data.reports.tables.model import Figure\nfrom research_data.domain.records import Period\n"
    found = [module for module, _ in _imports(source, "research_data.aggregate") if _breaks("aggregate", module)]
    assert found == ["research_data.reports.tables.model"]


def test_an_import_from_reports_into_aggregate_is_not_a_break():
    source = "from research_data.aggregate.annual import fiscal_year_of\n"
    assert [module for module, _ in _imports(source, "research_data.reports") if _breaks("reports", module)] == []


@pytest.mark.parametrize("neighbour", ["store", "usecases", "fetch", "parse"])
def test_the_portfolio_importing_company_research_code_is_a_break(neighbour):
    source = f"from research_data.{neighbour}.anything import Something\n"
    found = [module for module, _ in _imports(source, "research_data.portfolio") if _breaks("portfolio", module)]
    assert found == [f"research_data.{neighbour}.anything"]


@pytest.mark.parametrize("layer", ["store", "usecases", "fetch", "parse"])
def test_company_research_code_importing_the_portfolio_is_a_break(layer):
    source = "from research_data.portfolio.holdings import Holding\n"
    found = [module for module, _ in _imports(source, f"research_data.{layer}") if _breaks(layer, module)]
    assert found == ["research_data.portfolio.holdings"]


def test_the_portfolio_may_import_the_domain_and_the_interfaces_may_import_the_portfolio():
    domain = "from research_data.domain.records import Period\n"
    portfolio = "from research_data.portfolio.holdings import Holding\n"
    assert [m for m, _ in _imports(domain, "research_data.portfolio") if _breaks("portfolio", m)] == []
    assert [m for m, _ in _imports(portfolio, "research_data.interfaces") if _breaks("interfaces", m)] == []


def test_an_entry_point_naming_a_use_case_module_is_a_break():
    source = "from research_data.usecases import prices\nfrom research_data.usecases.context import ServiceContext\n"
    found = [module for module, _ in _imports(source, "research_data.interfaces") if _breaks("interfaces", module)]
    assert found == ["research_data.usecases", "research_data.usecases.context"]


def test_an_entry_point_may_name_the_operations_and_the_errors():
    source = "from research_data.usecases.operations import DEFAULT_ROWS\nfrom research_data.usecases.errors import UnknownTable\n"
    assert [m for m, _ in _imports(source, "research_data.interfaces") if _breaks("interfaces", m)] == []


def test_an_entry_point_naming_the_ports_is_a_break():
    source = "from research_data.usecases.ports import Store\n"
    found = [module for module, _ in _imports(source, "research_data.interfaces") if _breaks("interfaces", module)]
    assert found == ["research_data.usecases.ports"]


def test_only_the_name_list_reader_names_other_use_case_modules():
    source = "from research_data.usecases import read\n"
    found = [module for module, _ in _imports(source, "research_data.interfaces") if _breaks("interfaces", module)]
    assert found == ["research_data.usecases"]
    assert [m for m, _ in _imports(source, "research_data.interfaces") if _breaks("interfaces", m, NAME_LIST_READER)] == []


def test_every_import_form_is_seen():
    source = """
import research_data.store.sqlite_store
import json
from research_data import config
from research_data.usecases.ports import SecSource
from . import sibling
from .sibling import helper
from ..fetch import sec_source
from ..store.sqlite_store import SqliteStore


def late():
    from ..aggregate.annual import fiscal_year_of
"""
    assert sorted(_imports(source, "research_data.usecases")) == sorted([
        ("research_data.store.sqlite_store", ()),
        ("research_data.config", ()),
        ("research_data.usecases.ports", ("SecSource",)),
        ("research_data.usecases.sibling", ()),
        ("research_data.usecases.sibling", ("helper",)),
        ("research_data.fetch", ("sec_source",)),
        ("research_data.store.sqlite_store", ("SqliteStore",)),
        ("research_data.aggregate.annual", ("fiscal_year_of",)),
    ])


def test_a_relative_import_in_a_sub_package_resolves_to_its_layer():
    source = "from ...store import sqlite_store\nfrom ...domain.records import Period\n"
    assert _imports(source, "research_data.interfaces.web") == [
        ("research_data.store", ("sqlite_store",)),
        ("research_data.domain.records", ("Period",)),
    ]


def test_the_store_may_import_any_module_under_the_ports_package():
    source = ("from research_data.usecases.ports.company_store import Store\n"
              "from research_data.usecases.ports import Storage\n")
    assert [m for m, _ in _imports(source, "research_data.store.postgres") if _breaks("store", m)] == []


def test_a_module_whose_name_only_starts_like_the_ports_package_is_a_break():
    source = "from research_data.usecases.ports_extra import Anything\n"
    found = [m for m, _ in _imports(source, "research_data.store") if _breaks("store", m)]
    assert found == ["research_data.usecases.ports_extra"]


def test_an_entry_point_may_import_any_module_under_the_operations_package():
    source = "from research_data.usecases.operations.collection import CollectionOperations\n"
    assert [m for m, _ in _imports(source, "research_data.interfaces.http") if _breaks("interfaces", m)] == []


def test_nothing_the_service_runs_names_a_subject():
    folders = [PACKAGE / "usecases", PACKAGE / "interfaces", PACKAGE / "store" / "postgres"]
    files = [path for folder in folders for path in folder.rglob("*.py")]
    files += [PACKAGE / "runtime.py", PACKAGE / "config.py", PACKAGE / "__main__.py"]
    assert [str(path.relative_to(PACKAGE)) for path in files if "subject" in path.read_text().lower()] == []
