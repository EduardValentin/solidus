import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[2] / "src" / "research_data"
STORE_ERRORS = frozenset({"UnknownTable", "UnknownColumn", "SchemaMismatch", "DatabaseBusy"})
ALLOWED = {
    "domain": {"domain"},
    "fetch": {"domain", "fetch", "config"},
    "parse": {"domain", "parse"},
    "aggregate": {"domain", "aggregate"},
    "store": {"domain", "store"},
    "usecases": {"domain", "fetch", "parse", "aggregate", "store", "usecases", "config"},
    "interfaces": {"usecases", "domain", "config", "interfaces"},
}


def _imports(path: Path) -> list[tuple[str, tuple[str, ...]]]:
    imported = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module == "research_data":
            imported.extend((f"research_data.{alias.name}", ()) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("research_data."):
            imported.append((node.module, tuple(alias.name for alias in node.names)))
        elif isinstance(node, ast.Import):
            imported.extend((alias.name, ()) for alias in node.names if alias.name.startswith("research_data"))
    return imported


def _layer(module: str) -> str:
    return module.split(".")[1]


def _breaks(layer: str, module: str, names: tuple[str, ...]) -> bool:
    target = _layer(module)
    if target in ALLOWED[layer]:
        return False
    return not (layer == "interfaces" and target == "store" and names and set(names) <= STORE_ERRORS)


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_each_layer_imports_only_the_layers_below_it(layer):
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted((PACKAGE / layer).glob("*.py"))
        for module, names in _imports(path)
        if _breaks(layer, module, names)
    ]
    assert breaks == []
