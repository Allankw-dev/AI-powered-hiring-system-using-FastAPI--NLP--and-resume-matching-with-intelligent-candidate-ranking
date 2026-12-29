"""Import every model so Base.metadata knows about all tables."""
__all__ = ["User", "Job", "Resume", "Application", "EmailLog", "ConsentRecord", "EmailOptOut", "ApplicationEvent", "ApplicantNote", "SavedJob"]

from .user import User  # noqa: F401
from .job import Job  # noqa: F401
from .resume import Resume  # noqa: F401
from .application import Application  # noqa: F401
from .email_log import EmailLog  # noqa: F401
from .consent import ConsentRecord  # noqa: F401
from .email_optout import EmailOptOut  # noqa: F401
from .application_event import ApplicationEvent  # noqa: F401
from .applicant_note import ApplicantNote  # noqa: F401
from .saved_job import SavedJob  # noqa: F401
