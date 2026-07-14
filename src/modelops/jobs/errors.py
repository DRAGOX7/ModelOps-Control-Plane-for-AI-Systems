"""Typed errors raised by the local job system."""


class JobError(RuntimeError):
    """Base class for job-system failures."""


class JobNotFoundError(JobError):
    """The requested job does not exist."""


class JobQueueFullError(JobError):
    """The bounded executor cannot accept another job."""


class UnknownJobTypeError(JobError):
    """No explicitly registered handler exists for the requested type."""


class InvalidJobTransitionError(JobError):
    """A job status transition is not allowed."""


class JobCancellationError(JobError):
    """A cancellation request cannot be applied."""


class JobExecutionError(JobError):
    """A handler failed while executing a job."""
