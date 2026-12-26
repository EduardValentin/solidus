from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from solidus.kernel.facade import InvalidTicker, ticker_symbol
from solidus.run_plans.plans.close_gaps import CloseGapsPlan, SUMMARY
from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.plans.judgment import judge_step
from solidus.run_plans.plans.review import review_steps
from solidus.run_plans.plans.section_reviews import (
    Close,
    cut_findings,
    end_step,
    point_count,
    section_review,
    settled,
    Standing,
    standing_of,
    Subject,
    Withhold,
)
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

MOST_PEERS = 4
LINK, PICK, LOAD = "peers.link", "peers.pick", "peers.load"
NOBODY_LINKED = "no peer is named or linked"
PEERS_NOT_A_LIST = ("request.peers must be a list of tickers; "
                    "leave it out to use the linked peers or to have them picked")
BUSINESS = Subject("business", "business-analyst",
                   ("explain_simply", "competitive_position", "business", "customers", "strategy", "risks"))
CALL_TRENDS = Subject("call_trends", "call-trend-analyst", ("call_trends",))
MANAGEMENT = Subject("management", "management-analyst", ("management", "capital_allocation"))
COMPETITORS = Subject("competitors", "competitor-analyst", ("competitors",))
JUDGED_AT_ONCE = ("income_statement", "balance_sheet", "cash_flow_statement", "debt_and_footnotes",
                  "accounting_choices", "cash_spent", "working_capital_and_inventory", "insider_transactions")
JUDGED_AFTER_THE_TRENDS = "guidance_against_results"


@dataclass(frozen=True)
class ResearchWork:
    """What the service does for a research run; each function takes the company's ticker first."""

    link_peers: Callable[[str, Sequence[str]], str]
    await_peer_loads: Callable[[str], str]
    peers_of: Callable[[str], Sequence[str]]
    # at most eight, newest first, written FY2026Q1
    latest_quarters: Callable[[str], Sequence[str]]
    # id and title of every panel on the page that is not hidden
    panels: Callable[[str], Sequence[tuple[int, str]]]
    withhold: Withhold
    close: Close
    # the status stored for each saved section, by key
    states: Callable[[str], Mapping[str, str]]


class ResearchPlan(PlanDefaults):
    """The kind of run that writes a company's sections and standard judgments, once its peers are loaded and the
    gaps in the figures closed."""

    kind = "research"
    default_budget_usd = 25.0

    def __init__(self, work: ResearchWork, close_gaps: CloseGapsPlan) -> None:
        self._work = work
        self._close_gaps = close_gaps

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        named = request.get("peers")
        if named is None:
            return []
        if not isinstance(named, list):
            return [PEERS_NOT_A_LIST]
        symbols = [_symbol(entry) for entry in named]
        peers = set(symbols) - {None}
        reasons = [PEERS_NOT_A_LIST] if None in symbols else []
        if len(peers) > MOST_PEERS:
            reasons.append(f"request.peers names {len(peers)} companies; "
                           f"a research run takes at most {MOST_PEERS}")
        if company in peers:
            reasons.append(f"request.peers names {company} itself; name other companies")
        return reasons

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        company = request["company"]
        if LINK not in done:
            return [ServiceStep(LINK, lambda: self._link(company, request.get("peers")))]
        if done[LINK].text == NOBODY_LINKED and PICK not in done:
            return [AgentStep(PICK, COMPETITORS.writer, f"Company: {company}\nTask: pick_peers")]
        if LOAD not in done:
            return [ServiceStep(LOAD, lambda: self._work.await_peer_loads(company))]
        if SUMMARY not in done:
            return self._close_gaps.steps(request, done)
        return [*self._subject_steps(company, done), *_judge_steps(company, done)]

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str:
        company = request["company"]
        subjects = [*self._call_subjects(company), CALL_TRENDS, MANAGEMENT, BUSINESS, COMPETITORS]
        peers = self._work.peers_of(company)
        keys = [key for subject in subjects for key in subject.keys]
        standing = standing_of(company, subjects, done, self._work.states(company))
        return "\n".join([
            f"Peers: {', '.join(peers)}." if peers else "No peer is linked.",
            f"{len(standing.passed)} of {len(keys)} sections passed their reviews.",
            *review_lines(company, subjects, done),
            *unreviewed_lines(standing),
            (f"Withheld with findings: {', '.join(standing.withheld)}." if standing.withheld
             else "No section was withheld."),
            f"{sum(key.startswith('judge.') for key in done)} judgments were asked for.",
        ])

    def _link(self, company: str, named: Sequence[str] | None) -> str:
        """The text says whether peers must be picked, so a pick that stopped part-way is taken up again."""
        if named:
            return self._work.link_peers(company, list(dict.fromkeys(map(ticker_symbol, named))))
        linked = self._work.peers_of(company)
        return f"peers already linked: {', '.join(linked)}" if linked else NOBODY_LINKED

    def _call_subjects(self, company: str) -> list[Subject]:
        return [call_subject(f"calls/{quarter}") for quarter in self._work.latest_quarters(company)]

    def _subject_steps(self, company: str, done: Mapping[str, StepResult]) -> list[Step]:
        calls = self._call_subjects(company)
        subjects = [
            *calls,
            *([CALL_TRENDS] if all(settled(company, call, done) for call in calls) else []),
            *([MANAGEMENT] if settled(company, CALL_TRENDS, done) else []),
            BUSINESS,
            COMPETITORS,
        ]
        return subject_steps(company, subjects, done, self._work.withhold, self._work.close,
                             self._work.panels(company))


def call_subject(key: str) -> Subject:
    return Subject(key.replace("/", "."), "call-analyst", (key,))


def subject_steps(company: str, subjects: Sequence[Subject], done: Mapping[str, StepResult], withhold: Withhold,
                  close: Close, panels: Sequence[tuple[int, str]]) -> list[Step]:
    """The next steps of each subject, with the ones that end a review first."""
    ending = [end_step(company, subject, done, withhold, close) for subject in subjects]
    return [
        *(step for step in ending if step is not None),
        *(step for subject in subjects for step in review_steps(section_review(company, subject, panels), done)),
    ]


def review_lines(company: str, subjects: Sequence[Subject], done: Mapping[str, StepResult]) -> list[str]:
    """What the reviews of a run cut, and how many prose points they left open; nothing when neither happened."""
    cut = [finding for subject in subjects for finding in cut_findings(company, subject, done)]
    points = point_count(company, subjects, done)
    return [
        *(["Cut, or given a source, for these findings:", *cut] if cut else []),
        *([f"Open prose points: {points}."] if points else []),
    ]


def unreviewed_lines(standing: Standing) -> list[str]:
    if not standing.unreviewed:
        return []
    return [f"Shown as passed, but not through every review: {', '.join(standing.unreviewed)}."]


def _judge_steps(company: str, done: Mapping[str, StepResult]) -> list[Step]:
    keys = [*JUDGED_AT_ONCE, *([JUDGED_AFTER_THE_TRENDS] if settled(company, CALL_TRENDS, done) else [])]
    steps = [judge_step(company, f"statement:{key}", "judge") for key in keys]
    return [step for step in steps if step.key not in done]


def _symbol(entry: object) -> str | None:
    if not isinstance(entry, str):
        return None
    try:
        return ticker_symbol(entry)
    except InvalidTicker:
        return None
