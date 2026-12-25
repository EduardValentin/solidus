"""Dependency-facts adapter for the `arch` command: grimp, griffe and astroid supply the facts."""

import json
import os
import sys
from pathlib import Path

SOURCE_ROOTS = [
    {"root": "service/src", "import_root": "service/src"},
    {"root": "service/tests", "import_root": "service/tests"},
]

LANGUAGE_LEVEL_STDLIB = {
    "__future__", "abc", "bisect", "collections", "contextlib", "copy", "dataclasses", "datetime",
    "decimal", "difflib", "enum", "fractions", "functools", "hashlib", "heapq", "itertools", "json",
    "math", "numbers", "operator", "re", "statistics", "string", "textwrap", "types", "typing",
}

ABSTRACT_BASE_PATHS = {"typing.Protocol", "abc.ABC", "typing_extensions.Protocol"}
CWD = Path.cwd()

for entry in reversed(SOURCE_ROOTS):
    sys.path.insert(0, str(CWD / entry["import_root"]))

import astroid  # noqa: E402
import griffe  # noqa: E402
import grimp  # noqa: E402


class Layout:
    """Which files exist, what each is called, and which names grimp and griffe load."""

    def __init__(self):
        self.path_of = {}
        self.name_of = {}
        self.packages = []
        self.loose_modules = []
        for entry in SOURCE_ROOTS:
            self.scan(entry["root"], Path(entry["import_root"]))

    def scan(self, root, import_root):
        for directory, subdirectories, files in os.walk(root):
            subdirectories[:] = sorted(d for d in subdirectories if d != "__pycache__")
            for file in sorted(files):
                if file.endswith(".py"):
                    self.register(Path(directory) / file, import_root)
        for child in sorted((CWD / import_root).iterdir()):
            if child.is_dir() and child.name != "__pycache__" and any(child.rglob("*.py")):
                self.packages.append(child.name)
            elif child.suffix == ".py" and child.stem != "__init__":
                self.loose_modules.append(child.stem)

    def register(self, file, import_root):
        parts = list(file.relative_to(import_root).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        name = ".".join(parts)
        path = file.as_posix()
        self.name_of[path] = name
        if name:
            self.path_of.setdefault(name, path)

    def project_path(self, absolute):
        if not absolute:
            return None
        try:
            path = Path(absolute).resolve().relative_to(CWD.resolve()).as_posix()
        except ValueError:
            return None
        return path if path in self.name_of else None


class ImportGraph:
    """Modules, internal and external edges, from grimp."""

    def __init__(self, layout, request, warnings):
        self.layout = layout
        self.frameworks = set(request.get("frameworks", []))
        self.warnings = warnings
        self.full = grimp.build_graph(*layout.packages, include_external_packages=True, cache_dir=None)
        self.runtime_only = grimp.build_graph(
            *layout.packages, include_external_packages=True, exclude_type_checking_imports=True, cache_dir=None
        )

    def tag(self, name):
        if name in sys.stdlib_module_names:
            return "runtime"
        return "framework" if name in self.frameworks else "vendor"

    def internal_target(self, importer, imported):
        path = self.layout.path_of.get(imported)
        if path:
            return path
        sibling = (Path(self.layout.path_of[importer]).parent / f"{imported}.py").as_posix()
        return sibling if sibling in self.layout.name_of else None

    def edges(self):
        edges = []
        for importer, path in sorted(self.layout.path_of.items(), key=lambda item: item[1]):
            if importer not in self.full.modules:
                continue
            externals = set()
            for imported in sorted(self.full.find_modules_directly_imported_by(importer)):
                target = self.internal_target(importer, imported)
                if target is None:
                    externals.add(imported)
                elif target != path:
                    kept = self.runtime_only.direct_import_exists(importer=importer, imported=imported)
                    edge = {"from": path, "to": target, "kind": "import" if kept else "type-import"}
                    edges.append(edge)
            for name in sorted(externals - LANGUAGE_LEVEL_STDLIB):
                edges.append({"from": path, "external": {"name": name, "tag": self.tag(name)}})
        return edges


class Symbols:
    """Exports, implemented abstractions and signatures, from griffe."""

    def __init__(self, layout, ports):
        self.layout = layout
        self.ports = {(p["path"].removesuffix(".py") + ".py", p["symbol"]) for p in ports}
        roots = [str(CWD / entry["import_root"]) for entry in SOURCE_ROOTS]
        loader = griffe.GriffeLoader(search_paths=roots, allow_inspection=False)
        for name in layout.packages + layout.loose_modules:
            loader.load(name)
        loader.resolve_aliases(external=False, implicit=True)
        self.collection = loader.modules_collection

    def module(self, path):
        try:
            return self.collection[self.layout.name_of[path]]
        except KeyError:
            return None

    @staticmethod
    def final(member):
        try:
            return member.final_target if member.is_alias else member
        except griffe.AliasResolutionError:
            return None

    def declaring_path(self, member):
        return self.layout.project_path(member.filepath) if member is not None else None

    @staticmethod
    def is_abstract(cls):
        for base in cls.bases:
            if getattr(base, "canonical_path", str(base)).split("[")[0] in ABSTRACT_BASE_PATHS:
                return True
        return any(
            member.is_function and any(d.callable_path.endswith("abstractmethod") for d in member.decorators)
            for member in cls.members.values()
        )

    def exported_members(self, module):
        if module.exports is not None:
            names = [str(name) for name in module.exports]
            return [(n, self.final(module.members[n])) for n in names if n in module.members]
        return [
            (n, m) for n, m in module.members.items()
            if not m.is_alias and not n.startswith("_") and (m.is_class or m.is_function)
        ]

    def exports(self, module):
        counts = {"abstract": 0, "concrete": 0}
        for _, member in self.exported_members(module):
            abstract = member is not None and member.is_class and self.is_abstract(member)
            counts["abstract" if abstract else "concrete"] += 1
        return counts

    def implements(self, module):
        found = set()
        for member in module.members.values():
            if member.is_alias or not member.is_class:
                continue
            for base in member.resolved_bases:
                base_path = self.declaring_path(base)
                if base_path and (self.is_abstract(base) or (base_path, base.name) in self.ports):
                    found.add(base.name)
        return sorted(found)

    def annotation_types(self, annotation, own_path):
        found = set()
        for part in annotation.iterate(flat=True) if hasattr(annotation, "iterate") else ():
            name = getattr(part, "canonical_path", None)
            if not name:
                continue
            try:
                target = self.final(self.collection.get_member(name))
            except (KeyError, ValueError):
                continue
            target_path = self.declaring_path(target)
            if target_path and target_path != own_path and target.is_class:
                found.add((target.name, target_path))
        return found

    def public_annotations(self, member):
        if member.is_function:
            return [p.annotation for p in member.parameters] + [member.returns]
        found = []
        for child in member.members.values():
            if child.is_alias or (child.name.startswith("_") and child.name != "__init__"):
                continue
            if child.is_function:
                found += self.public_annotations(child)
            elif child.is_attribute:
                found.append(child.annotation)
        return found

    def signatures(self, module, path):
        result = []
        for name, member in self.exported_members(module):
            if member is None or member.is_alias or not (member.is_class or member.is_function):
                continue
            if self.declaring_path(member) != path:
                continue
            types = set()
            for annotation in self.public_annotations(member):
                types |= self.annotation_types(annotation, path)
            result.append({"symbol": name, "types": [{"symbol": s, "path": p} for s, p in sorted(types)]})
        return result


class Inference:
    """What each module constructs and which classes it tests with isinstance, from astroid."""

    def __init__(self, layout, warnings):
        self.layout = layout
        self.warnings = warnings
        self.failed = 0

    def declared_class(self, node, own_path):
        try:
            inferred = node.inferred()
        except astroid.AstroidError:
            self.failed += 1
            return None
        for candidate in inferred:
            if isinstance(candidate, astroid.nodes.ClassDef):
                path = self.layout.project_path(candidate.root().file)
                if path and path != own_path:
                    return candidate.name, path
        return None

    def facts(self, path):
        try:
            tree = astroid.MANAGER.ast_from_file(str(CWD / path), modname=self.layout.name_of[path])
        except astroid.AstroidError as error:
            self.warnings.append(f"{path}: astroid could not parse it, {error}")
            return [], []
        constructs, checks = set(), set()
        for call in tree.nodes_of_class(astroid.nodes.Call):
            if getattr(call.func, "name", None) == "isinstance" and len(call.args) == 2:
                second = call.args[1]
                for candidate in second.elts if isinstance(second, astroid.nodes.Tuple) else [second]:
                    declared = self.declared_class(candidate, path)
                    if declared:
                        checks.add((*declared, call.lineno))
                continue
            declared = self.declared_class(call.func, path)
            if declared:
                constructs.add(declared)
        return (
            [{"symbol": s, "path": p} for s, p in sorted(constructs)],
            [{"symbol": s, "path": p, "line": line} for s, p, line in sorted(checks)],
        )


class SymbolImports:
    """Which names each module imports from each other project module, from its import statements."""

    def __init__(self, layout):
        self.layout = layout

    def named(self, path):
        """Imported module path -> the names taken from it; a module imported whole has none."""
        tree = astroid.MANAGER.ast_from_file(str(CWD / path), modname=self.layout.name_of[path])
        found = {}
        for statement in tree.nodes_of_class(astroid.nodes.ImportFrom):
            if statement.level:
                continue
            target = self.layout.path_of.get(statement.modname)
            for name, _ in statement.names:
                whole = self.layout.path_of.get(f"{statement.modname}.{name}")
                if whole:
                    found.setdefault(whole, set())
                elif target:
                    found.setdefault(target, set()).add(name)
        return found


def build_document(request):
    warnings = []
    layout = Layout()
    symbols = Symbols(layout, request.get("ports", []))
    graph = ImportGraph(layout, request, warnings)
    inference = Inference(layout, warnings)
    modules = []
    for path in sorted(layout.name_of):
        module = {"path": path}
        griffe_module = symbols.module(path)
        if griffe_module is not None:
            constructs, checks = inference.facts(path)
            module.update(
                exports=symbols.exports(griffe_module),
                implements=symbols.implements(griffe_module),
                constructs=constructs,
                signatures=symbols.signatures(griffe_module, path),
                typeChecks=checks,
            )
        else:
            warnings.append(f"{path}: griffe did not load it; no symbol facts")
        modules.append(module)
    for loose in layout.loose_modules:
        warnings.append(f"{layout.path_of[loose]}: a module outside any package; grimp reports no imports from it")
    if inference.failed:
        warnings.append(f"astroid could not infer {inference.failed} call or isinstance targets; they are not reported")
    imports = SymbolImports(layout)
    named = {path: imports.named(path) for path in layout.name_of if layout.name_of[path]}
    edges = graph.edges()
    for edge in edges:
        if "to" in edge:
            edge["symbols"] = sorted(named.get(edge["from"], {}).get(edge["to"], ()))
    capabilities = dict.fromkeys(["exports", "implements", "constructs", "signatures", "typeChecks"], True)
    capabilities["symbolImports"] = True
    return {
        "version": 1,
        "capabilities": capabilities,
        "modules": modules,
        "edges": edges,
        "warnings": sorted(set(warnings)),
    }


def main():
    raw = sys.stdin.read().strip()
    request = json.loads(raw) if raw else {}
    json.dump(build_document(request), sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
