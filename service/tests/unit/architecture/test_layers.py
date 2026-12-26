import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[3] / "src" / "solidus"
ALLOWED = {
    "kernel": {"kernel"},
    "figures": {"kernel", "figures"},
    "sources.sec.parse": {"kernel", "collection.ports", "sources.text", "sources.sec.parse"},
    "sources.text": {"kernel", "sources.text"},
    "sources.sec.fetch": {"kernel", "collection.ports", "sources.sec.fetch"},
    "sources.price": {"kernel", "collection.ports", "sources.price"},
    "sources.web": {"kernel", "collection.ports", "sources.web"},
    "storage.postgres": {"kernel", "collection.ports", "jobs.ports", "panels.ports", "research_items.ports", "projections.ports", "runs.ports", "kpis.ports", "threads.ports", "storage.postgres"},
    "storage.files": {"kernel", "collection.ports", "storage.files"},
    "reports.tables": {"kernel", "figures", "reports.tables"},
    "reports.citations": {"kernel", "reports.tables", "reports.citations"},
    "collection.ports": {"kernel", "collection.ports"},
    "jobs.ports": {"kernel", "jobs.ports"},
    "panels.ports": {"kernel", "panels.ports"},
    "panels.usecases": {
        "kernel", "figures", "reports.tables", "collection.ports", "figure_addresses.ports",
        "figure_addresses.usecases", "panels.ports", "panels.usecases",
    },
    "jobs.usecases": {"kernel", "jobs.ports", "jobs.usecases"},
    "figure_addresses.ports": {"kernel", "figure_addresses.ports"},
    "figure_addresses.usecases": {"kernel", "collection.ports", "figure_addresses.ports", "figure_addresses.usecases"},
    "explanations.ports": {"kernel", "explanations.ports"},
    "explanations.usecases": {
        "kernel", "figures", "collection.ports", "figure_addresses.ports", "figure_addresses.usecases",
        "reports.tables", "explanations.ports", "explanations.usecases",
    },
    "companies.ports": {"kernel", "companies.ports"},
    "companies.usecases": {"kernel", "companies.ports", "collection.ports", "jobs.ports", "companies.usecases"},
    "collection.usecases": {
        "kernel", "sources.text", "figures", "reports.citations", "collection.ports", "collection.usecases",
    },
    "research_items.ports": {"kernel", "research_items.ports"},
    "research_items.usecases": {
        "kernel", "figures", "collection.ports", "collection.usecases", "figure_addresses.ports", "figure_addresses.usecases",
        "reports.tables", "reports.citations", "companies.ports", "research_items.ports", "research_items.usecases",
    },
    "projections.ports": {"kernel", "projections.ports"},
    "projections.usecases": {
        "kernel", "figures", "collection.ports", "figure_addresses.ports", "companies.ports", "projections.ports",
        "research_items.ports", "projections.usecases",
    },
    "kpis.ports": {"kernel", "kpis.ports"},
    "kpis.usecases": {
        "kernel", "figures", "collection.ports", "figure_addresses.ports", "companies.ports", "kpis.ports",
        "kpis.usecases",
    },
    "runs.ports": {"kernel", "runs.ports"},
    "runs.usecases": {"kernel", "collection.ports", "jobs.ports", "runs.ports", "runs.usecases"},
    "run_plans.ports": {"kernel", "runs.ports", "run_plans.ports"},
    "run_plans.engine": {"kernel", "jobs.ports", "runs.ports", "runs.usecases", "run_plans.ports", "run_plans.engine"},
    "run_plans.plans": {"kernel", "runs.ports", "run_plans.ports", "run_plans.plans"},
    "threads.ports": {"kernel", "threads.ports"},
    "threads.usecases": {"kernel", "threads.ports", "threads.usecases"},
    "quarter_updates.ports": {"kernel", "quarter_updates.ports"},
    "quarter_updates.usecases": {"kernel", "quarter_updates.ports", "quarter_updates.usecases"},
    "agent_runtimes.claude_sdk": {"kernel", "runs.ports", "agent_runtimes.claude_sdk"},
    "agent_runtimes.definition_files": {"kernel", "runs.ports", "agent_runtimes.definition_files"},
    "interfaces.wire": {"kernel", "collection.ports", "companies.ports", "figure_addresses.ports", "explanations.ports", "panels.ports", "research_items.ports", "projections.ports", "runs.ports", "kpis.ports", "threads.ports", "quarter_updates.ports", "interfaces.wire"},
    "interfaces.http": {"kernel", "portfolio", "collection.ports", "companies.ports", "figure_addresses.ports", "explanations.ports", "panels.ports", "research_items.ports", "projections.ports", "runs.ports", "kpis.ports", "threads.ports", "quarter_updates.ports", "interfaces.wire", "interfaces.http"},
    "interfaces.mcp": {"kernel", "portfolio", "collection.ports", "companies.ports", "figure_addresses.ports", "explanations.ports", "panels.ports", "research_items.ports", "projections.ports", "runs.ports", "kpis.ports", "threads.ports", "quarter_updates.ports", "interfaces.wire", "interfaces.mcp"},
    "interfaces.worker": {"kernel", "jobs.ports", "interfaces.worker"},
    "portfolio": {"kernel", "portfolio"},
}
PORT_LEAVES = {
    "collection.ports", "jobs.ports", "panels.ports", "research_items.ports", "projections.ports", "runs.ports",
    "kpis.ports", "threads.ports", "quarter_updates.ports",
}
LEAVES_BY_DEPTH = sorted(ALLOWED, key=lambda leaf: -len(leaf))
STARTUP_MODULES = {"solidus.app.config", "solidus.app.runtime"}
DISK_MODULES = frozenset({"os", "shutil", "tempfile"})
USE_CASES_DIR = PACKAGE / "collection" / "usecases"


def _imports(source: str, package: str) -> list[tuple[str, tuple[str, ...]]]:
    parts = package.split(".")
    imported = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            base = parts[:len(parts) - (node.level - 1)] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            if node.module is None or module == "solidus":
                imported.extend((f"{module}.{alias.name}", ()) for alias in node.names)
            elif module.startswith("solidus."):
                imported.append((module, tuple(alias.name for alias in node.names)))
        elif isinstance(node, ast.Import):
            imported.extend((alias.name, ()) for alias in node.names if alias.name.startswith("solidus"))
    return imported


def _package_of(path: Path) -> str:
    return ".".join(path.parent.relative_to(PACKAGE.parent).parts)


def _leaf(module: str) -> str:
    inside = module.removeprefix("solidus.")
    for leaf in LEAVES_BY_DEPTH:
        if inside == leaf or inside.startswith(f"{leaf}."):
            return leaf
    return inside.split(".")[0]


def _leaf_dir(leaf: str) -> Path:
    return PACKAGE.joinpath(*leaf.split("."))


def _breaks(leaf: str, module: str) -> bool:
    return _leaf(module) not in ALLOWED[leaf]


@pytest.mark.parametrize("leaf", sorted(set(ALLOWED) - {"portfolio"}))
def test_each_leaf_imports_only_the_leaves_it_may_use(leaf):
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted(_leaf_dir(leaf).glob("*.py"))
        for module, _ in _imports(path.read_text(), _package_of(path))
        if _breaks(leaf, module)
    ]
    assert breaks == []


def test_only_the_startup_code_reads_the_configuration():
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted(PACKAGE.rglob("*.py"))
        if path.parent != PACKAGE / "app"
        for module, _ in _imports(path.read_text(), _package_of(path))
        if module in STARTUP_MODULES
    ]
    assert breaks == []


def _sdk_importers() -> list[str]:
    return [
        str(path.relative_to(PACKAGE))
        for path in sorted(PACKAGE.rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text()))
        if any(name.split(".")[0] == "claude_agent_sdk" for name in (
            [alias.name for alias in node.names] if isinstance(node, ast.Import)
            else [node.module or ""] if isinstance(node, ast.ImportFrom) else []))
    ]


def test_only_the_claude_adapter_imports_the_sdk():
    assert _sdk_importers() == ["agent_runtimes/claude_sdk/sdk.py"]


def _raw_table_users() -> list[str]:
    return [
        path.name
        for path in sorted(USE_CASES_DIR.rglob("*.py"))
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
        for folder in (USE_CASES_DIR, PACKAGE / "research_items" / "usecases")
        for path in sorted(folder.rglob("*.py"))
        for module in _disk_imports(path.read_text())
    ]
    assert breaks == []


PROPOSAL_MODULES = ("mappings.py", "breakdowns.py", "declarations.py")


def test_the_proposal_use_cases_do_not_import_the_collection_use_case():
    breaks = [
        f"{name} imports {module}"
        for name in PROPOSAL_MODULES
        for module, _ in _imports((USE_CASES_DIR / name).read_text(), "solidus.collection.usecases")
        if module == "solidus.collection.usecases.collect_company"
    ]
    assert breaks == []


def test_a_proposal_module_importing_the_collection_use_case_is_seen():
    source = "from solidus.collection.usecases.collect_company import CollectionFailed\n"
    found = [m for m, _ in _imports(source, "solidus.collection.usecases")]
    assert found == ["solidus.collection.usecases.collect_company"]


def test_only_the_data_reader_uses_the_raw_tables():
    assert _raw_table_users() == ["read.py"]


def test_every_disk_import_form_is_seen():
    source = "import os\nimport shutil as s\nfrom pathlib import Path, PurePosixPath\nfrom tempfile import mkstemp\n"
    assert sorted(_disk_imports(source)) == ["os", "pathlib.Path", "shutil", "tempfile"]


def test_a_dotted_import_of_a_disk_module_is_seen():
    assert _disk_imports("import os.path\nimport tempfile.helpers as helpers\n") == ["os.path", "tempfile.helpers"]


def test_the_adapters_may_name_only_the_ports_of_the_use_cases():
    adapters = [leaf for leaf in ALLOWED if leaf.split(".")[0] in ("sources", "storage") and leaf != "sources.sec.parse"
                and leaf != "sources.text"]
    assert adapters
    assert all(ALLOWED[leaf] - {"kernel", leaf} <= PORT_LEAVES for leaf in adapters)
    assert all("collection.ports" in ALLOWED[leaf] for leaf in adapters)


@pytest.mark.parametrize("source", [
    "from solidus.collection.usecases.facade import load_company\n",
    "from solidus.companies.usecases.facade import CompanyService\n",
])
def test_the_job_use_case_imports_no_handler(source):
    assert ALLOWED["jobs.usecases"] == {"kernel", "jobs.ports", "jobs.usecases"}
    assert [m for m, _ in _imports(source, "solidus.jobs.usecases") if _breaks("jobs.usecases", m)] != []


@pytest.mark.parametrize("source", [
    "from solidus.collection.usecases.facade import load_company\n",
    "from solidus.jobs.usecases.facade import JobRunner\n",
    "from solidus.figures.facade import NOT_REPORTED\n",
    "from solidus.reports.tables.facade import build_table\n",
])
def test_the_company_use_case_imports_no_other_areas_port_or_module(source):
    assert ALLOWED["companies.usecases"] == {
        "kernel", "companies.ports", "collection.ports", "jobs.ports", "companies.usecases",
    }
    found = [m for m, _ in _imports(source, "solidus.companies.usecases") if _breaks("companies.usecases", m)]
    assert found != []


@pytest.mark.parametrize("source", [
    "from solidus.run_plans.engine.facade import RunEngine\n",
    "from solidus.run_plans.plans.facade import CloseGapsPlan\n",
])
def test_the_run_use_case_imports_no_run_plan(source):
    assert ALLOWED["runs.usecases"] == {"kernel", "collection.ports", "jobs.ports", "runs.ports", "runs.usecases"}
    assert [m for m, _ in _imports(source, "solidus.runs.usecases") if _breaks("runs.usecases", m)] != []


RESOLVER = PACKAGE / "figure_addresses" / "usecases" / "resolver.py"
RESOLVER_MAY_IMPORT = {"solidus.kernel.facade", "solidus.figure_addresses.ports.facade"}


def test_the_resolver_imports_no_figure_source():
    imported = {module for module, _ in _imports(RESOLVER.read_text(), "solidus.figure_addresses.usecases")}
    assert imported <= RESOLVER_MAY_IMPORT


@pytest.mark.parametrize("source", [
    "from solidus.figure_addresses.usecases.store_sources import LineItemFigureSource\n",
    "from solidus.figure_addresses.usecases import text_figure_source\n",
    "from solidus.collection.ports.facade import Storage\n",
])
def test_an_import_the_resolver_may_not_make_is_seen(source):
    imported = {module for module, _ in _imports(source, "solidus.figure_addresses.usecases")}
    assert not imported <= RESOLVER_MAY_IMPORT


@pytest.mark.parametrize("module", [
    "solidus.storage.postgres.facade",
    "solidus.sources.sec.fetch.facade",
    "solidus.collection.usecases.facade",
    "solidus.companies.ports.facade",
    "solidus.reports.tables.facade",
])
def test_the_figure_use_cases_import_no_adapter_and_no_other_use_case(module):
    assert ALLOWED["figure_addresses.usecases"] == {
        "kernel", "collection.ports", "figure_addresses.ports", "figure_addresses.usecases",
    }
    assert _breaks("figure_addresses.usecases", module)


def test_report_tables_and_citations_live_in_the_reports_package():
    assert (PACKAGE / "reports" / "tables").is_dir()
    assert (PACKAGE / "reports" / "citations" / "citations.py").is_file()
    assert not (PACKAGE / "figures" / "tables").exists()
    assert not (PACKAGE / "figures" / "citations.py").exists()


def test_an_import_from_figures_into_reports_is_a_break():
    source = "from solidus.reports.tables.model import Figure\nfrom solidus.kernel.records import Period\n"
    found = [module for module, _ in _imports(source, "solidus.figures") if _breaks("figures", module)]
    assert found == ["solidus.reports.tables.model"]


def test_an_import_from_reports_into_figures_is_not_a_break():
    source = "from solidus.figures.annual import fiscal_year_of\n"
    assert [module for module, _ in _imports(source, "solidus.reports.tables") if _breaks("reports.tables", module)] == []


@pytest.mark.parametrize("neighbour", ["storage.postgres", "collection.usecases", "sources.sec.fetch", "sources.sec.parse"])
def test_the_portfolio_importing_company_research_code_is_a_break(neighbour):
    source = f"from solidus.{neighbour}.anything import Something\n"
    found = [module for module, _ in _imports(source, "solidus.portfolio") if _breaks("portfolio", module)]
    assert found == [f"solidus.{neighbour}.anything"]


@pytest.mark.parametrize("leaf", ["storage.postgres", "collection.usecases", "sources.sec.fetch", "sources.sec.parse"])
def test_company_research_code_importing_the_portfolio_is_a_break(leaf):
    source = "from solidus.portfolio.holdings import Holding\n"
    found = [module for module, _ in _imports(source, f"solidus.{leaf}") if _breaks(leaf, module)]
    assert found == ["solidus.portfolio.holdings"]


def test_the_portfolio_may_import_the_kernel_and_the_interfaces_may_import_the_portfolio():
    kernel = "from solidus.kernel.records import Period\n"
    portfolio = "from solidus.portfolio.holdings import Holding\n"
    assert [m for m, _ in _imports(kernel, "solidus.portfolio") if _breaks("portfolio", m)] == []
    assert [m for m, _ in _imports(portfolio, "solidus.interfaces.http") if _breaks("interfaces.http", m)] == []


def test_an_entry_point_naming_a_use_case_module_is_a_break():
    source = "from solidus.collection.usecases import prices\nfrom solidus.collection.usecases.context import ServiceContext\n"
    found = [module for module, _ in _imports(source, "solidus.interfaces.http") if _breaks("interfaces.http", module)]
    assert found == ["solidus.collection.usecases", "solidus.collection.usecases.context"]


def test_an_entry_point_may_name_the_ports_facade():
    source = ("from solidus.collection.ports.facade import DEFAULT_ROWS, CollectionOperations\n"
              "from solidus.collection.ports.facade import UnknownTable\n")
    assert [m for m, _ in _imports(source, "solidus.interfaces.http") if _breaks("interfaces.http", m)] == []


def test_the_name_list_reader_may_not_name_use_case_modules_either():
    source = "from solidus.collection.usecases import read\n"
    found = [module for module, _ in _imports(source, "solidus.interfaces.wire") if _breaks("interfaces.wire", module)]
    assert found == ["solidus.collection.usecases"]


def test_every_import_form_is_seen():
    source = """
import solidus.storage.postgres.company_store
import json
from solidus import app
from solidus.collection.ports.facade import SecSource
from . import sibling
from .sibling import helper
from ..fetch import sec_source
from ..storage.postgres.company_store import PostgresStore


def late():
    from ..figures.annual import fiscal_year_of
"""
    assert sorted(_imports(source, "solidus.collection.usecases")) == sorted([
        ("solidus.storage.postgres.company_store", ()),
        ("solidus.app", ()),
        ("solidus.collection.ports.facade", ("SecSource",)),
        ("solidus.collection.usecases.sibling", ()),
        ("solidus.collection.usecases.sibling", ("helper",)),
        ("solidus.collection.fetch", ("sec_source",)),
        ("solidus.collection.storage.postgres.company_store", ("PostgresStore",)),
        ("solidus.collection.figures.annual", ("fiscal_year_of",)),
    ])


def test_a_relative_import_in_a_sub_package_resolves_to_its_leaf():
    source = "from ...storage import company_store\nfrom ...kernel.records import Period\n"
    assert _imports(source, "solidus.interfaces.http") == [
        ("solidus.storage", ("company_store",)),
        ("solidus.kernel.records", ("Period",)),
    ]


def test_a_module_is_attributed_to_the_deepest_leaf_that_holds_it():
    assert _leaf("solidus.sources.sec.parse.form4") == "sources.sec.parse"
    assert _leaf("solidus.collection.ports.facade") == "collection.ports"
    assert _leaf("solidus.app.config") == "app"


def test_a_leaf_whose_name_only_starts_like_another_is_a_break():
    source = "from solidus.collection.ports_extra import Anything\n"
    found = [m for m, _ in _imports(source, "solidus.storage.postgres") if _breaks("storage.postgres", m)]
    assert found == ["solidus.collection.ports_extra"]


def test_nothing_the_service_runs_names_a_subject():
    folders = [USE_CASES_DIR, PACKAGE / "interfaces", PACKAGE / "storage" / "postgres"]
    files = [path for folder in folders for path in folder.rglob("*.py")]
    files += [PACKAGE / "app" / name for name in ("runtime.py", "config.py", "__main__.py")]
    assert [str(path.relative_to(PACKAGE)) for path in files if "subject" in path.read_text().lower()] == []


LEAF_RULE_ROOTS = (PACKAGE, Path(__file__).parents[2])
CODE_SUFFIXES = {".py", ".sql"}


def _code_files_in_folders_with_subfolders(root: Path) -> list[str]:
    found = []
    for folder in [root, *(path for path in root.rglob("*") if path.is_dir() and path.name != "__pycache__")]:
        if not any(child.is_dir() and child.name != "__pycache__" for child in folder.iterdir()):
            continue
        for child in sorted(folder.iterdir()):
            empty_marker = child.name == "__init__.py" and child.read_text().strip() == ""
            if child.is_file() and child.suffix in CODE_SUFFIXES and not empty_marker:
                found.append(str(child.relative_to(root.parent)))
    return found


def test_only_leaf_folders_hold_code():
    assert [f for root in LEAF_RULE_ROOTS for f in _code_files_in_folders_with_subfolders(root)] == []


def test_a_code_file_beside_a_subfolder_is_seen(tmp_path):
    (tmp_path / "area" / "leaf").mkdir(parents=True)
    (tmp_path / "area" / "__init__.py").write_text("")
    (tmp_path / "area" / "helper.py").write_text("X = 1\n")
    (tmp_path / "area" / "leaf" / "module.py").write_text("X = 1\n")
    assert _code_files_in_folders_with_subfolders(tmp_path) == [f"{tmp_path.name}/area/helper.py"]


def _facade_breaks(source: str, importer_package: str) -> list[str]:
    importer = _leaf(importer_package)
    return [
        module
        for module, _ in _imports(source, importer_package)
        if _leaf(module) != importer
        and module != f"solidus.{_leaf(module)}.facade"
    ]


def test_leaves_import_one_another_only_through_the_facade():
    breaks = [
        f"{path.relative_to(PACKAGE)} imports {module}"
        for path in sorted(PACKAGE.rglob("*.py"))
        for module in _facade_breaks(path.read_text(), _package_of(path))
    ]
    assert breaks == []


def test_an_import_of_another_leafs_internal_module_is_a_break():
    source = "from solidus.kernel.records import Period\nfrom solidus.kernel.facade import Period as P\n"
    assert _facade_breaks(source, "solidus.figures") == ["solidus.kernel.records"]


def test_an_import_of_a_leafs_own_modules_is_not_a_break():
    assert _facade_breaks("from solidus.figures.annual import AnnualFacts\n", "solidus.figures") == []


def test_the_startup_code_goes_through_the_facades_too():
    source = "from solidus.storage.postgres.company_store import PostgresStorage\n"
    assert _facade_breaks(source, "solidus.app") == ["solidus.storage.postgres.company_store"]


def test_a_plan_importing_the_engine_is_a_break():
    source = "from solidus.run_plans.engine.facade import RunEngine\n"
    assert [m for m, _ in _imports(source, "solidus.run_plans.plans") if _breaks("run_plans.plans", m)] != []
