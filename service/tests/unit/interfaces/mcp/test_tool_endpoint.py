from fakes import RecordingOperations, operations_with
from solidus.interfaces.mcp.facade import build_tool_endpoint


def endpoint_for(operations):
    return build_tool_endpoint(operations_with(collection=operations, companies=operations, figures=operations))


def test_the_endpoint_holds_a_handler_and_a_lifespan():
    endpoint = endpoint_for(RecordingOperations())
    assert callable(endpoint.handler) and callable(endpoint.lifespan)
