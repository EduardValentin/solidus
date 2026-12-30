from pydantic import BaseModel, Field

from solidus.interfaces.wire.facade import descriptions
from solidus.threads.ports.facade import QuestionScope, ReplyState


class MessageSend(BaseModel):
    text: str = Field(description=descriptions.MESSAGE_TEXT)
    scope: QuestionScope | None = Field(None, description=descriptions.QUESTION_SCOPE)
    follow_up_to: int | None = Field(None, description=descriptions.FOLLOW_UP_TO)


class StartedRun(BaseModel):
    run_id: int
    kind: str
    status_label: str


class Reply(BaseModel):
    run_id: int
    state: ReplyState
    text: str | None
    error: str | None
    started_runs: list[StartedRun]


class ThreadMessage(BaseModel):
    id: int
    text: str
    sent_at: str
    reply: Reply


class SentMessage(BaseModel):
    message: ThreadMessage
    question_id: int
    run_id: int


class WorkingReply(BaseModel):
    question_id: int
    message_id: int
    run_id: int


class QuestionGroup(BaseModel):
    question_id: int
    question: str
    last_activity: str
    follow_ups: int
    state: ReplyState
    can_follow_up: bool
    messages: list[ThreadMessage]


class Thread(BaseModel):
    company: str
    working: WorkingReply | None
    groups: list[QuestionGroup]
    more: int
