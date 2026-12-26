from pydantic import BaseModel

from solidus.interfaces.http.panel_models import BrokenPanelAnswer, Grid, PanelAnswer, Template


class TemplateSummary(Template):
    panels: int
    companies: int


class TemplateListAnswer(BaseModel):
    templates: list[TemplateSummary]
    more: int


class TemplateAnswer(Template):
    companies: list[str]
    grid: Grid
    panels: list[PanelAnswer | BrokenPanelAnswer]


class CreatedTemplateAnswer(TemplateAnswer):
    created: bool


class NotCopiedPanel(BaseModel):
    key: str
    title: str | None
    reason: str


class SavedTemplateAnswer(TemplateAnswer):
    not_copied: list[NotCopiedPanel]


class DeletedTemplateAnswer(BaseModel):
    template_id: int
    deleted: bool
    companies_returned_to_default: list[str]
