from collections.abc import Callable

from solidus.kernel.facade import CompanyDocument

ReadDocument = Callable[[str, str], CompanyDocument]
