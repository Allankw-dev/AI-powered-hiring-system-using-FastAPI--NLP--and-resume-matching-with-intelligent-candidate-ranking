from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class ApplicantNote(Base):
    """A recruiter's private note on an application. A new table, so no existing table changes.

    author_id is a plain number (not a foreign key) so deleting a recruiter's account never blocks on their notes.
    """

    __tablename__ = "applicant_notes"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    author_id = Column(Integer, nullable=False)
    note = Column(Text, nullable=False)
    tags = Column(String(200), nullable=True)  # comma separated, already cleaned
    created_at = Column(DateTime, server_default=func.now())
