"""Application timeline: record what happened and read it back."""
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.application_event import ApplicationEvent

KINDS = ("submitted", "shortlisted", "rejected", "withdrawn", "reopened")


def record_event(db: Session, application_id: int, kind: str) -> None:
    """Add a timeline step. The caller commits."""
    if kind not in KINDS:
        return  # unknown statuses are simply not shown on the timeline
    db.add(ApplicationEvent(application_id=application_id, kind=kind))


def timelines_for(db: Session, applications: list[Application]) -> dict[int, list[dict]]:
    """{application_id: [{'kind', 'at'}, ...]} oldest first. Applications that pre-date the timeline still get a 'submitted' step."""
    ids = [a.id for a in applications]
    by_app: dict[int, list[dict]] = {i: [] for i in ids}
    if ids:
        rows = db.query(ApplicationEvent).filter(ApplicationEvent.application_id.in_(ids)).order_by(ApplicationEvent.id).all()
        for e in rows:
            by_app[e.application_id].append({"kind": e.kind, "at": e.created_at})
    for a in applications:
        if not any(step["kind"] == "submitted" for step in by_app[a.id]):
            by_app[a.id].insert(0, {"kind": "submitted", "at": a.applied_at})
    return by_app
