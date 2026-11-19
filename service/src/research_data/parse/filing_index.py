from dataclasses import dataclass

from research_data.parse.xbrl_instance import parse_xml

LINK_SUFFIXES = ("_cal.xml", "_def.xml", "_lab.xml", "_pre.xml")
NOT_INSTANCES = {"FilingSummary.xml", "defnref.xml"}


class NoStructuredData(LookupError):
    pass


@dataclass(frozen=True)
class FilingFiles:
    instance: str
    presentation: str
    calculation: str | None
    labels: str
    summary: str


@dataclass(frozen=True)
class StatementRef:
    role: str
    name: str


def _is_instance(name: str) -> bool:
    return (
        name.endswith(".xml")
        and name not in NOT_INSTANCES
        and not name.endswith(LINK_SUFFIXES)
        and not (name.startswith("R") and name[1:-4].isdigit())
    )


def locate_files(index: dict) -> FilingFiles:
    names = [item["name"] for item in index.get("directory", {}).get("item", [])]
    instances = [n for n in names if _is_instance(n)]
    if not instances:
        raise NoStructuredData("no XBRL instance file in the filing folder")
    stem = instances[0].removesuffix("_htm.xml").removesuffix(".xml")
    wanted = {suffix: f"{stem}{suffix}" for suffix in ("_pre.xml", "_cal.xml", "_lab.xml")}
    for suffix in ("_pre.xml", "_lab.xml"):
        if wanted[suffix] not in names:
            raise NoStructuredData(f"{wanted[suffix]} is missing from the filing folder")
    if "FilingSummary.xml" not in names:
        raise NoStructuredData("FilingSummary.xml is missing from the filing folder")
    return FilingFiles(
        instance=instances[0],
        presentation=wanted["_pre.xml"],
        calculation=wanted["_cal.xml"] if wanted["_cal.xml"] in names else None,
        labels=wanted["_lab.xml"],
        summary="FilingSummary.xml",
    )


def parse_summary(xml: bytes) -> list[StatementRef]:
    return [
        StatementRef(report.findtext("Role"), report.findtext("ShortName"))
        for report in parse_xml(xml).iter("Report")
        if report.findtext("MenuCategory") == "Statements"
    ]
