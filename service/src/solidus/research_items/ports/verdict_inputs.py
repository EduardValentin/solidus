from typing import Protocol

from solidus.kernel.facade import VerdictInputs


class VerdictInputsSource(Protocol):
    def inputs(self, company: str) -> VerdictInputs | None:
        """None when the company has no stored projection."""
        ...
