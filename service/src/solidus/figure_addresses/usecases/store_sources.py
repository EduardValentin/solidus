from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.ports.facade import FigureSource
from solidus.figure_addresses.usecases.breakdown_source import BreakdownFigureSource
from solidus.figure_addresses.usecases.line_item_source import LineItemFigureSource
from solidus.figure_addresses.usecases.metric_source import MetricFigureSource
from solidus.figure_addresses.usecases.text_figure_source import TextFigureSource


def store_figure_sources(reader: StoreReader) -> tuple[FigureSource, ...]:
    return (
        LineItemFigureSource(reader),
        MetricFigureSource(reader),
        BreakdownFigureSource(reader),
        TextFigureSource(reader),
    )
