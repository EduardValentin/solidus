import threading
from collections.abc import Sequence
from functools import cache

from solidus.kernel.facade import InvalidTicker, ticker_symbol
from solidus.threads.ports.facade import Message, QuestionScope, ThreadRefused
from solidus.threads.usecases.answers import group_answer, is_answered, message_answer, reply_text
from solidus.threads.usecases.groups import Group, grouped, matching, question_id_of
from solidus.threads.usecases.reply_input import Exchange, reply_input
from solidus.threads.usecases.thread_ports import Resume, ThreadPorts

MOST_CHARACTERS = 4000
MOST_GROUPS = 50


class ThreadService:
    def __init__(self, ports: ThreadPorts) -> None:
        self._ports = ports
        self._store = ports.store
        # A company has one reply at a time, and this process serves every send
        self._sending = threading.Lock()

    def notebook(self, *, company: str) -> dict:
        return {"edits": self._store.edits(_ticker(company, []))}

    def save_edit(self, *, company: str, revision: int, change: dict) -> dict:
        ticker = _ticker(company, [])
        if not self._ports.is_loaded(ticker):
            raise ThreadRefused(["Load the company before saving an edit."])
        answers = {copy["key"]: copy["original"] for copy in change.get("copies", [])
                   if copy["key"].startswith("answer:")}
        if answers and change["action"] != "Undo":
            for message in self._store.messages(ticker):
                key = f"answer:{message.scope}:{question_id_of(message)}:{message.id}"
                if key in answers and answers.pop(key) != reply_text(self._ports.run_of(message.run_id)):
                    raise ThreadRefused(["An answer changed. Refresh and review the new text."])
            if answers:
                raise ThreadRefused(["A selected answer no longer exists."])
        if not self._store.append_edit(ticker, revision, change):
            raise ThreadRefused(["Your notebook changed. Reopen the passage and try again."])
        return {"revision": revision + 1}

    def send_message(self, *, company: str, text: str, follow_up_to: int | None = None,
                     scope: QuestionScope | None = None) -> dict:
        text = text.strip()
        reasons = _text_refusals(text)
        ticker = _ticker(company, reasons)
        with self._sending:
            messages = self._store.messages(ticker)
            header = self._ports.company_header(ticker)
            working = self._being_written(ticker, messages)
            group = None
            if follow_up_to is not None:
                group = _group_of(messages, follow_up_to)
                reasons += self._follow_up_refusals(ticker, follow_up_to, group, working)
            _refuse(reasons + _company_refusals(ticker, header is not None, working))
            if group:
                if scope is not None and scope != group.question.scope:
                    raise ThreadRefused(["A follow-up belongs to the same history as its question."])
                scope = group.question.scope
            scope = scope or "company"
            earlier = () if group is None else group.messages
            run = self._start_reply(ticker, header, earlier, text, scope)
            message = self._store.add(ticker, text, None if group is None else group.question.id, run["id"], scope)
        return _sent_answer(message, run)

    def retry_message(self, *, company: str, message_id: int) -> dict:
        ticker = _ticker(company, [])
        with self._sending:
            messages = self._store.messages(ticker)
            header = self._ports.company_header(ticker)
            group = _group_of(messages, message_id)
            message = next((each for each in messages if each.id == message_id), None)
            reasons = []
            if message is None:
                reasons.append(_unknown_message(ticker, message_id))
            elif self._ports.run_of(message.run_id)["status"] == "completed":
                reasons.append(f"message {message_id} already has its reply; ask a follow-up with send_message")
            working = self._being_written(ticker, messages)
            _refuse(reasons + _company_refusals(ticker, header is not None, working))
            run = self._start_reply(ticker, header, group.before(message), message.text, group.question.scope,
                                    retry=True)
            message = self._store.sent_again(message_id, run["id"])
        return _sent_answer(message, run)

    def thread(self, *, company: str, search: str | None = None, limit: int = 20, offset: int = 0,
               scope: QuestionScope = "company") -> dict:
        reasons = []
        if not 1 <= limit <= MOST_GROUPS:
            reasons.append(f"limit must be between 1 and {MOST_GROUPS}")
        if offset < 0:
            reasons.append("offset must be 0 or more")
        ticker = _ticker(company, reasons)
        _refuse(reasons + _company_refusals(ticker, self._ports.is_loaded(ticker), None))
        run_of = cache(self._ports.run_of)
        messages = self._store.messages(ticker)
        working = self._being_written(ticker, messages)
        selected = [group for group in grouped(messages) if group.question.scope == scope]
        titles = {copy["key"]: copy["text"] for edit in self._store.edits(ticker)
                  for copy in edit["copies"] if copy["key"].startswith("title:")} if search else {}
        groups = matching(selected, search, lambda message: reply_text(run_of(message.run_id)), titles)
        shown = groups[offset:offset + limit]
        return {
            "company": ticker,
            "working": None if working is None else {
                "question_id": question_id_of(working), "message_id": working.id, "run_id": working.run_id},
            "groups": [group_answer(group, run_of, self._ports.runs_started_by) for group in shown],
            "more": max(len(groups) - offset - len(shown), 0),
        }

    def _being_written(self, company: str, messages: Sequence[Message]) -> Message | None:
        # Not always the message sent last: `continue_run` can set an older reply to work again
        active = self._ports.active_runs(company)
        return next((message for message in reversed(messages) if message.run_id in active), None)

    def _start_reply(self, company: str, header: str, earlier: Sequence[Message], text: str,
                     scope: QuestionScope, *, retry: bool = False) -> dict:
        exchanges = [Exchange(message, self._ports.run_of(message.run_id)) for message in earlier]
        resume = None
        if exchanges and not retry:
            latest = exchanges[-1]
            conversation = latest.run.get("conversation")
            # An older reply retried or continued after this turn is absent from its transcript.
            if (conversation and latest.run["status"] == "completed"
                    and all(exchange.run["finished_at"] <= latest.run["created_at"] for exchange in exchanges[:-1])):
                resume = Resume(conversation, reply_input(header, (), text))
        return self._ports.start_reply(company, reply_input(header, exchanges, text), scope, resume)

    def _follow_up_refusals(self, company: str, message_id: int, group: Group | None,
                            working: Message | None) -> list[str]:
        if group is None:
            return [_unknown_message(company, message_id)]
        # retry_message cannot help a question whose reply is still being written
        if working in group.messages or any(is_answered(self._ports.run_of(message.run_id))
                                            for message in group.messages):
            return []
        return [f"question {group.question.id} has no answer to follow up on; send it again with retry_message"]


def _text_refusals(text: str) -> list[str]:
    if not text:
        return ["text is required; write the question or the request"]
    if len(text) > MOST_CHARACTERS:
        return [f"text has {len(text)} characters; a message holds at most {MOST_CHARACTERS}"]
    return []


def _company_refusals(company: str, loaded: bool, working: Message | None) -> list[str]:
    if not loaded:
        return [f"{company} is not loaded; load it with request_load first"]
    if working is not None:
        return [f"a reply is still being written for {company}; read it with thread, or cancel run {working.run_id}"]
    return []


def _ticker(company: str, reasons: list[str]) -> str:
    """Refuses at once with `reasons` when the ticker is malformed: nothing more can be checked."""
    try:
        return ticker_symbol(company)
    except InvalidTicker as refused:
        raise ThreadRefused([*reasons, str(refused)]) from refused


def _group_of(messages: Sequence[Message], message_id: int) -> Group | None:
    return next((group for group in grouped(messages) if any(each.id == message_id for each in group.messages)), None)


def _unknown_message(company: str, message_id: int) -> str:
    return f"{company} has no message {message_id}; list the questions with thread"


def _refuse(reasons: Sequence[str]) -> None:
    if reasons:
        raise ThreadRefused(reasons)


def _sent_answer(message: Message, run: dict) -> dict:
    return {"message": message_answer(message, run, []), "question_id": question_id_of(message),
            "run_id": message.run_id}
