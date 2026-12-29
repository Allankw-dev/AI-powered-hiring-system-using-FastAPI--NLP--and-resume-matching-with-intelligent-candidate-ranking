from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class ApplicationEvent(Base):
    """One step in an application's life (submitted, shortlisted, rejected, reopened, withdrawn). A new table, so no existing table changes."""

    __tablename__ = "application_events"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    kind = Column(String(30), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
