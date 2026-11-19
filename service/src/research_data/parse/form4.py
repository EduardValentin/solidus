from datetime import date

from lxml import etree

from research_data.domain.records import InsiderTransaction
from research_data.parse.sec_json import MalformedPayload
from research_data.parse.xbrl_instance import parse_xml

OPEN_MARKET_CODES = frozenset({"P", "S"})
DISPOSED = "D"
TRUE_FLAGS = frozenset({"1", "true"})
ROOT = "ownershipDocument"


def parse_form4(xml: bytes) -> list[InsiderTransaction]:
    """Ownership document XML (forms 4 and 4/A), the filing's source rather than its XSL rendering.
    reportingOwner: one per reporting person; rptOwnerName and reportingOwnerRelationship
      (isDirector, isOfficer with officerTitle, isTenPercentOwner) are read
    nonDerivativeTable/nonDerivativeTransaction: common-stock trades; transactionDate, transactionCode,
      transactionShares, transactionPricePerShare (may be absent) and transactionAcquiredDisposedCode are read
    (derivativeTransaction, options and units, is not read: an exercise reports in both tables)
    """
    root = parse_xml(xml)
    if root.tag != ROOT:
        raise MalformedPayload(f"ownership payload has root {root.tag}, not {ROOT}")
    owners = root.findall("reportingOwner")
    names = [name for owner in owners if (name := _text(owner, "reportingOwnerId/rptOwnerName"))]
    if not names:
        raise MalformedPayload("ownership payload names no reporting owner")
    insider = " & ".join(names)
    role = ", ".join(dict.fromkeys(role for owner in owners for role in _roles(owner)))
    return [_transaction(node, insider, role) for node in root.iterfind(".//nonDerivativeTransaction")]


def _text(node: etree._Element, path: str) -> str | None:
    text = node.findtext(path)
    return text.strip() if text and text.strip() else None


def _required(node: etree._Element, path: str) -> str:
    text = _text(node, path)
    if text is None:
        raise MalformedPayload(f"ownership payload is missing {path}")
    return text


def _number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        raise MalformedPayload(f"ownership payload has a bad number {text!r}") from None


def _roles(owner: etree._Element) -> list[str]:
    relationship = owner.find("reportingOwnerRelationship")
    if relationship is None:
        return []
    roles = []
    if _text(relationship, "isDirector") in TRUE_FLAGS:
        roles.append("Director")
    if _text(relationship, "isOfficer") in TRUE_FLAGS:
        title = _text(relationship, "officerTitle")
        roles.append(f"Officer: {title}" if title else "Officer")
    if _text(relationship, "isTenPercentOwner") in TRUE_FLAGS:
        roles.append("10% owner")
    return roles


def _transaction(node: etree._Element, insider: str, role: str) -> InsiderTransaction:
    when = _required(node, "transactionDate/value")
    try:
        traded = date.fromisoformat(when[:10])
    except ValueError:
        raise MalformedPayload(f"ownership payload has a bad date {when!r}") from None
    code = _required(node, "transactionCoding/transactionCode")
    shares = _number(_required(node, "transactionAmounts/transactionShares/value"))
    direction = _required(node, "transactionAmounts/transactionAcquiredDisposedCode/value")
    price = _text(node, "transactionAmounts/transactionPricePerShare/value")
    return InsiderTransaction(
        insider=insider,
        role=role,
        date=traded,
        code=code,
        shares=-shares if direction.upper() == DISPOSED else shares,
        price=None if price is None else _number(price),
        open_market=code in OPEN_MARKET_CODES,
    )
