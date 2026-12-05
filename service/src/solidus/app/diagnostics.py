import logging

logger = logging.getLogger("solidus.collection")


class LoggingDiagnostics:
    def exception(self, message: str, *arguments: object) -> None:
        logger.exception(message, *arguments)

    def warning(self, message: str, *arguments: object) -> None:
        logger.warning(message, *arguments)
