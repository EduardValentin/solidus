import inspect
from typing import get_type_hints

from solidus.interfaces.wire.operations import Operations

HTTP_ONLY = frozenset({"view_document", "notebook", "save_edit"})
TOOL_ONLY = frozenset({"report_findings"})


def tool_names() -> frozenset[str]:
    protocols = [get_type_hints(area.fget)["return"] for area in vars(Operations).values() if isinstance(area, property)]
    return TOOL_ONLY | {name for protocol in protocols for name, method in vars(protocol).items()
                        if inspect.isfunction(method) and not name.startswith("_")} - HTTP_ONLY
