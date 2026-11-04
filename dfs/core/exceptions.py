class DfsError(Exception):
    """Base exception for all dfs errors."""

    def __init__(self, message: str, error_code: str | None = None) -> None:
        super().__init__(message)
        self.error_code = error_code


class ConfigError(DfsError):
    """Configuration-related errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-0001")


class ExternalToolError(DfsError):
    """External tool dependency errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-0005")


class DeviceError(DfsError):
    """Device communication and ADB errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-1003")


class ForensicsError(DfsError):
    """Forensic analysis errors (snapshot, timeline, correlation)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-3001")


class ExtractionError(DfsError):
    """Data extraction errors (SMS, contacts, browser, location)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-2001")


class ExploitError(DfsError):
    """Exploitation framework errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-4005")


class AuditTrailError(DfsError):
    """An audit record could not be written to the case it belongs to.

    Raised for a live operation, after it ran: a case that does not contain the
    operation is the failure this trail exists to prevent, and a warning in a log
    nobody reads is how a high-risk action ends up saying nothing happened. A
    simulation logs instead, because nothing occurred that the case has to
    account for.

    It derives from :class:`DfsError` rather than ``RuntimeError`` so the CLI's
    own handler turns it into a Click error carrying this message, instead of the
    generic "Unexpected error while running …" a bare runtime error produced
    while the record — and the fact the action ran — went unsaid.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-4007")


class RuntimeInstrumentationError(DfsError):
    """Frida/runtime instrumentation errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-5001")


class IntelligenceError(DfsError):
    """CVE intel, OSV.dev, intelligence gathering errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-6005")


class ReportingError(DfsError):
    """Report generation errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-7003")


class ExportCancelled(DfsError):
    """A bundle export stopped because the operator cancelled it.

    Distinct from :class:`ReportingError`: the bundle was not refused by the
    record, it was abandoned, and the caller must delete the partial archive it
    was filling rather than report a failed export of a case that has nothing
    wrong with it.
    """

    def __init__(self, message: str = "bundle export cancelled") -> None:
        super().__init__(message, error_code="DF-7004")


class CustodyTamperError(DfsError):
    """Chain-of-custody forensic tampering/integrity validation errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-8001")


class CustodyConfigError(DfsError):
    """Chain-of-custody sealing configuration errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-8002")


class ArtifactOutsideCaseError(DfsError, ValueError):
    """An artifact path lies outside the case root and cannot travel with the bundle.

    Registration used to accept such a path and store it absolute, so the case
    verified only on the machine that wrote it and a re-hash read whatever sat at
    that path afterwards (scan F-10). Also a :class:`ValueError`, because the
    caller passed a path registration cannot accept.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, error_code="DF-8003")


class RateLimitExceeded(DeviceError):
    """A device operation was refused because it exceeded the configured rate limit.

    Raised instead of silently proceeding, so a throttled operation can never be
    mistaken for one that ran. See `dfs/core/rate_limiter.py` and the
    `rate_limit_per_device` / `rate_limit_global` config keys.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.error_code = "DF-1004"
