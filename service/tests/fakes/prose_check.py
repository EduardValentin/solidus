class FakeProseCheck:
    def __init__(self) -> None:
        self.findings_by_text: dict[str, list[str]] = {}
        self.checked: list[tuple[str, list[str]]] = []

    def findings(self, company, texts):
        self.checked.append((company, list(texts)))
        return [self.findings_by_text.get(text, []) for text in texts]
