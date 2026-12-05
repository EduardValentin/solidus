from lxml import etree

from solidus.kernel.facade import MalformedPayload


def parse_xml(xml: bytes) -> etree._Element:
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        return etree.fromstring(xml, parser)
    except etree.XMLSyntaxError as error:
        raise MalformedPayload(f"filing payload is not valid XML: {error}") from error
