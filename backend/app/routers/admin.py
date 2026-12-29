import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.dep import get_db, require_admin
from app.core.limiter import client_ip, limiter
from app.models.applicant_note import ApplicantNote
from app.models.application import Application
from app.models.email_log import EmailLog
from app.models.email_optout import EmailOptOut
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.admin import CandidateEmailRequest, NoteCreate
from app.services.email_service import send_admin_email
from app.services.events import record_event
from app.services.ranking import apply_scores, loads_list, refresh_rankings, score_application

logger = logging.getLogger(__name__)

# Every route in this router needs an admin. Declaring it on the router (not only
# on each function) means a route added later can never be left open by mistake.
router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("/top-candidates")
@limiter.limit("30/minute")
def top_candidates(
    request: Request,
    job_id: int | None = Query(default=None, description="Only this job"),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    query = (
        db.query(Application, User, Job)
        .join(User, Application.user_id == User.id)
        .join(Job, Application.job_id == Job.id)
    )
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)

    rows = query.order_by(Application.overall_score.desc().nullslast(), Application.id.asc()).limit(limit).all()

    ids = [app_row.id for app_row, _user, _job in rows]
    notes_by_app: dict[int, list] = {i: [] for i in ids}
    if ids:
        for n in db.query(ApplicantNote).filter(ApplicantNote.application_id.in_(ids)).all():
            notes_by_app[n.application_id].append(n)

    def _tags(app_id: int) -> list[str]:
        found: list[str] = []
        for n in notes_by_app[app_id]:
            for t in (n.tags or "").split(","):
                if t and t not in found:
                    found.append(t)
        return found

    return [
        {
            "application_id": app_row.id,
            "job_id": job.id,
            "applicant_name": user.full_name,
            "applicant_email": user.email,
            "job_title": job.title,
            "company": job.company,
            "overall_score": float(app_row.overall_score or 0),
            "semantic_score": app_row.semantic_score,
            "skills_score": app_row.skills_score,
            "experience_score": app_row.experience_score,
            "verification_score": app_row.verification_score,
            "matched_skills": loads_list(app_row.matched_skills),
            "missing_skills": loads_list(app_row.missing_skills),
            "ranking_position": app_row.ranking_position,
            "status": app_row.status,
            "notes_count": len(notes_by_app[app_row.id]),
            "tags": _tags(app_row.id),
        }
        for app_row, user, job in rows
    ]


def _set_status(db: Session, application_id: int, new_status: str, admin_id: int, event: str | None = None) -> None:
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    if str(application.status or "").lower() == "withdrawn":
        raise HTTPException(status_code=400, detail="The candidate withdrew this application")
    application.status = new_status
    record_event(db, application.id, event or new_status)
    db.commit()
    logger.info("AUDIT admin=%s set application=%s to %s", admin_id, application_id, new_status)


@router.post("/applications/{application_id}/shortlist")
@limiter.limit("20/minute")
def shortlist_candidate(
    request: Request, application_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)
):
    _set_status(db, application_id, "shortlisted", current_user.id)
    return {"message": "Candidate shortlisted successfully"}


@router.post("/applications/{application_id}/reject")
@limiter.limit("20/minute")
def reject_candidate(
    request: Request, application_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)
):
    _set_status(db, application_id, "rejected", current_user.id)
    return {"message": "Candidate rejected successfully"}


@router.post("/applications/{application_id}/reopen")
@limiter.limit("20/minute")
def reopen_application(
    request: Request, application_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)
):
    """Undo a decision: the application goes back to waiting."""
    application = db.query(Application).filter(Application.id == application_id).first()
    if application and str(application.status or "").lower() not in ("shortlisted", "rejected", "withdrawn"):
        raise HTTPException(status_code=400, detail="This application has no decision to undo")
    _set_status(db, application_id, "submitted", current_user.id, event="reopened")
    return {"message": "Application is waiting for a decision again"}


@router.post("/send-email")
@limiter.limit("10/minute")
def send_email_to_candidate(
    request: Request,
    payload: CandidateEmailRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
):
    application = db.query(Application).filter(Application.id == payload.application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    user = db.query(User).filter(User.id == application.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if db.query(EmailOptOut).filter(EmailOptOut.email == user.email.lower()).first():
        raise HTTPException(status_code=409, detail="This candidate has unsubscribed from emails, so nothing was sent.")

    background_tasks.add_task(
        send_admin_email,
        recipient_email=user.email,
        subject=payload.subject,
        message_body=payload.message_body,
    )

    db.add(EmailLog(
        application_id=application.id,
        recipient_email=user.email,
        subject=payload.subject,
        message_body=payload.message_body,
        sent_by=current_user.id,
    ))
    db.commit()
    logger.info("AUDIT admin=%s emailed application=%s", current_user.id, application.id)

    return {"message": f"Email queued for {user.email}"}


@router.post("/jobs/{job_id}/rescore")
@limiter.limit("5/minute")
def rescore_job_applications(
    request: Request, job_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)
):
    """Re-run the matching for every application to this job (use after editing the job)."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    applications = db.query(Application).filter(Application.job_id == job_id).all()
    rescored = 0
    for application in applications:
        resume = db.query(Resume).filter(Resume.id == application.resume_id).first()
        if not resume:
            continue
        apply_scores(application, score_application(job, resume))
        rescored += 1

    db.flush()
    refresh_rankings(db, job_id)
    db.commit()
    logger.info("AUDIT admin=%s re-scored job=%s (%s applications)", current_user.id, job_id, rescored)
    return {"message": f"Re-scored {rescored} application(s)", "rescored": rescored}


@router.get("/client-ip")
@limiter.limit("10/minute")
def debug_client_ip(request: Request, current_user=Depends(require_admin)):
    """Shows which IP the rate limiter sees. If every visitor shows the same
    address, raise TRUSTED_PROXY_HOPS (e.g. to 2)."""
    return {
        "rate_limit_key": client_ip(request),
        "x_forwarded_for": request.headers.get("x-forwarded-for"),
        "socket_peer": request.client.host if request.client else None,
    }


def _application_or_404(db: Session, application_id: int) -> Application:
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


def _note_out(n: ApplicantNote, admin_id: int) -> dict:
    return {
        "id": n.id,
        "note": n.note,
        "tags": [t for t in (n.tags or "").split(",") if t],
        "created_at": n.created_at,
        "mine": n.author_id == admin_id,
    }


@router.get("/applications/{application_id}/notes")
@limiter.limit("60/minute")
def list_notes(request: Request, application_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    _application_or_404(db, application_id)
    rows = db.query(ApplicantNote).filter(ApplicantNote.application_id == application_id).order_by(ApplicantNote.id.desc()).all()
    return [_note_out(n, current_user.id) for n in rows]


@router.post("/applications/{application_id}/notes", status_code=201)
@limiter.limit("30/minute")
def add_note(request: Request, application_id: int, payload: NoteCreate, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    _application_or_404(db, application_id)
    note = ApplicantNote(application_id=application_id, author_id=current_user.id, note=payload.note, tags=payload.tags or None)
    db.add(note)
    db.commit()
    db.refresh(note)
    logger.info("AUDIT admin=%s added a note to application=%s", current_user.id, application_id)
    return _note_out(note, current_user.id)


@router.delete("/notes/{note_id}")
@limiter.limit("30/minute")
def delete_note(request: Request, note_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    note = db.query(ApplicantNote).filter(ApplicantNote.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    db.delete(note)
    db.commit()
    logger.info("AUDIT admin=%s deleted note=%s", current_user.id, note_id)
    return {"message": "Note deleted"}
