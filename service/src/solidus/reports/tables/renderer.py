from solidus.kernel.facade import ReportData
from solidus.reports.tables.catalogue import build_table
from solidus.reports.tables.model import render


class TableRenderer:
    def render(self, table: str, data: ReportData) -> str:
        return render(build_table(table, data))
