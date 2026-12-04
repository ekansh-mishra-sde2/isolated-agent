"""Errors raised by the supplied tools (names fixed by data/tools.md)."""


class ToolError(Exception):
    """Base class so the orchestrator can tell tool failures from programming errors."""


class CustomerNotFound(ToolError):
    """get_account_state got a customer id that does not exist. Permanent: do not retry."""


class UpstreamTimeout(ToolError):
    """The account service did not answer. Transient: safe to retry."""


class InvalidCategory(ToolError):
    """raise_service_request got a category that is not a POL-SVC-006 queue. Permanent."""
