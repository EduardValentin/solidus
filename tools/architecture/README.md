# Architecture adapter

`adapter.py` gives the `arch` command the dependency facts of the Python service: it maps grimp,
griffe and astroid output to the adapter document. Run it from the repository root; it analyses the
files of the working directory, and uv supplies the pinned tools, so nothing is installed by hand.
Adapter command, and by hand with a request on standard input:

    uv run --no-project --with grimp==3.20 --with griffe==2.4.1 --with astroid==4.3.4 python "${ARCH_SOURCE_ROOT:-.}/tools/architecture/adapter.py"
    echo '{"version":1,"frameworks":[],"ports":[]}' | uv run --no-project --with grimp==3.20 --with griffe==2.4.1 --with astroid==4.3.4 python tools/architecture/adapter.py

Settings: `SOURCE_ROOTS` at the top of the script, each a `root` to analyse and the `import_root` its module names resolve from.
`LANGUAGE_LEVEL_STDLIB` lists standard-library modules that are the language's own data structures and pure computation; they get no external edge. Every other standard-library module is `runtime`.

Facts: modules, import and type-import edges, externals (grimp); `exports`, `implements`, `signatures` (griffe); `constructs`, `typeChecks` and the `symbols` of an import edge (astroid).
`symbols` names what an import statement takes from a module; an edge without names imports the module whole. Modules outside any package (`service/tests/fakes.py` and two more) are listed without import edges.
