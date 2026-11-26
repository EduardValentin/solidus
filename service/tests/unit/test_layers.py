import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[2] / "src" / "research_data"
STORE_ERRORS = frozenset({"UnknownTable", "UnknownColumn", "SchemaMismatch", "DatabaseBusy"})
ALLOWED = {
    "domain": {"domain"},
    "fetch": {"domain", "fetch"},
    "parse": {"domain", "parse"},
    "aggregate": {"domain", "aggregate"},
    "store": {"domain", "store"},
    "usecases": {"domain", "fetch", "parse", "aggregate", "store", "usecases"},
    "interfaces": {"usecases", "domain", "interfaces"},
}
MODULES_ALLOWED_TO = {layer: set() for layer in ALLOWED} | {"fetch": {"research_data.usecases.ports"}}
DISK_MODULES = frozenset({"os", "shutil", "tempfile"})
DISK_ACCESS_EXEMPT = {"context.py": "builds the database path until the storage interface exists (step 3)"}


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


def _breaks(layer: str, module: str, names: tuple[str, ...]) -> bool:
    target = _layer(module)
    if target in ALLOWED[layer]:
        return False
    if module in MODULES_ALLOWED_TO[layer]:
        return False
    return not (layer == "interfaces" and target == "store" and names and set(names) <= STORE_ERRORS)


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_each_layer_imports_only_the_layers_below_it(layer):
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted((PACKAGE / layer).rglob("*.py"))
        for module, names in _imports(path.read_text(), _package_of(path))
        if _breaks(layer, module, names)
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


def _disk_imports(source: str) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names if alias.name in DISK_MODULES)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            if node.module in DISK_MODULES:
                found.append(node.module)
            elif node.module == "pathlib":
                found.extend(f"pathlib.{alias.name}" for alias in node.names if alias.name == "Path")
    return found


def test_no_use_case_touches_the_disk_except_through_the_file_interface():
    breaks = [
        f"{path.name} imports {module}"
        for path in sorted((PACKAGE / "usecases").rglob("*.py"))
        if path.name not in DISK_ACCESS_EXEMPT
        for module in _disk_imports(path.read_text())
    ]
    assert breaks == []


def test_every_disk_import_form_is_seen():
    source = "import os\nimport shutil as s\nfrom pathlib import Path, PurePosixPath\nfrom tempfile import mkstemp\n"
    assert sorted(_disk_imports(source)) == ["os", "pathlib.Path", "shutil", "tempfile"]


def test_the_fetch_layer_names_the_ports_module_and_nothing_else_of_the_use_cases():
    assert MODULES_ALLOWED_TO["fetch"] == {"research_data.usecases.ports"}


def test_every_import_form_is_seen():
    source = """
import research_data.store.sqlite_store
import json
from research_data import config
from research_data.fetch.sec_source import SecSource
from . import sibling
from .sibling import helper
from ..fetch import sec_source
from ..store.sqlite_store import SchemaMismatch


def late():
    from ..aggregate.annual import fiscal_year_of
"""
    assert sorted(_imports(source, "research_data.usecases")) == sorted([
        ("research_data.store.sqlite_store", ()),
        ("research_data.config", ()),
        ("research_data.fetch.sec_source", ("SecSource",)),
        ("research_data.usecases.sibling", ()),
        ("research_data.usecases.sibling", ("helper",)),
        ("research_data.fetch", ("sec_source",)),
        ("research_data.store.sqlite_store", ("SchemaMismatch",)),
        ("research_data.aggregate.annual", ("fiscal_year_of",)),
    ])


def test_a_relative_import_in_a_sub_package_resolves_to_its_layer():
    source = "from ...store import sqlite_store\nfrom ...domain.records import Period\n"
    assert _imports(source, "research_data.interfaces.web") == [
        ("research_data.store", ("sqlite_store",)),
        ("research_data.domain.records", ("Period",)),
    ]
