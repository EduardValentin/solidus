from collections.abc import Callable

from solidus.kernel.facade import Job

Note = Callable[[str], None]
JobHandler = Callable[[Job, Note], None]
