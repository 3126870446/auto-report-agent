"""Custom exception hierarchy for the auto-report-agent system."""


class AutoReportError(Exception):
    """Base exception for all auto-report-agent errors."""
    pass


class ConfigError(AutoReportError):
    """Raised when configuration is missing or invalid."""
    pass


class DataFetchError(AutoReportError):
    """Raised when data fetching from a source fails."""
    pass


class DataCleanError(AutoReportError):
    """Raised when data cleaning/transformation fails."""
    pass


class ReportGenerateError(AutoReportError):
    """Raised when report generation fails."""
    pass


class PushError(AutoReportError):
    """Raised when pushing/delivering a report fails."""
    pass
