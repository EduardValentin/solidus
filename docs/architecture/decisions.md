# Architecture rules

The owner's rules for how the service's code is organised. They apply to every change under `service/src/` and to the tests that mirror it.

## Components are folders

- Every folder is a bounded context, a namespace that the architecture treats as a component.
- The code is structured by component, never by technical layer alone.
- A nested folder is a subdomain of the folder that holds it.

## Code lives in leaf folders

- A folder that contains other folders holds no code files. A code file there could not be attributed to one component.
- Code files exist only in leaf folders.
- A package marker that holds no code (an empty `__init__.py`) is not a code file.

## Components talk through a public facade

- Each component exposes one public facade. Other components import only that facade, never its internal modules.
