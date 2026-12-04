"""Fill a LOCAL development database with sample jobs, candidates and applications.

    cd backend
    ENVIRONMENT=development DATABASE_URL=sqlite:///./hiring.db python -m scripts.seed_demo

Creates (all passwords are "DemoPass1"):
    admin@example.com   (admin: sign in through the Admin 2FA page; set OTP_DELIVERY=log to read the code in the server log)
    wanjiru@example.com, brian@example.com, amina@example.com, david@example.com   (candidates)
Refuses to run when ENVIRONMENT is production, so it cannot touch a live database.
"""
import hashlib
import json

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import ApplicantNote, Application, Job, Resume, User
from app.services.events import record_event
from app.services.ai_engine import estimate_experience, extract_skills
from app.services.ranking import apply_scores, refresh_rankings, score_application

PASSWORD = "DemoPass1"

JOBS = [
    ("Customer support lead", "Safari Logistics", 3,
     "Lead a team of six support agents handling customer queries by phone, email and chat. Own the support process, "
     "report weekly on response times and coach agents. Strong communication and leadership skills are needed.",
     "communication, leadership, excel, customer service"),
    ("Data analyst", "Kijani Foods", 2,
     "Analyse sales and supply data to find trends, build dashboards and present findings to managers. "
     "You will write SQL queries and clean data in Python.",
     "sql, python, excel, power bi"),
    ("Backend developer", "Mtaani Health", 3,
     "Build and maintain REST APIs for a health records platform. Write tests, review code and deploy services with Docker.",
     "python, fastapi, postgresql, docker, git"),
    ("Accounts assistant", "Nairobi Data Co", 1,
     "Record invoices and payments, reconcile accounts and prepare monthly reports for the finance team.",
     "excel, accounting, communication"),
]

CANDIDATES = [
    ("Wanjiru Mwangi", "wanjiru@example.com", "Wanjiru Mwangi\nwanjiru@example.com +254 712 345 678\n"
     "Support team lead 2019 - 2024. Led a team of eight agents, improved response times, strong communication and leadership. "
     "Daily Excel reporting and customer service. Customer service diploma 2018."),
    ("Brian Otieno", "brian@example.com", "Brian Otieno\nbrian@example.com +254 722 111 222\n"
     "Data analyst 2020 - 2024. SQL, Python and Excel for sales reporting. Built Power BI dashboards. Git for version control."),
    ("Amina Hassan", "amina@example.com", "Amina Hassan\namina@example.com +254 733 987 654\n"
     "Backend developer 2018 - 2024. Python, FastAPI, PostgreSQL, Docker and Git. Wrote automated tests and REST APIs."),
    ("David Kiptoo", "david@example.com", "David Kiptoo\ndavid@example.com +254 700 000 111\n"
     "Accounts clerk 2023 - 2024. Excel, accounting, invoices, communication with suppliers."),
]

APPLY = {  # candidate email -> job titles
    "wanjiru@example.com": ["Customer support lead", "Accounts assistant"],
    "brian@example.com": ["Data analyst", "Customer support lead", "Accounts assistant"],
    "amina@example.com": ["Backend developer", "Data analyst"],
    "david@example.com": ["Accounts assistant", "Customer support lead"],
}


def main() -> None:
    if settings.is_production:
        raise SystemExit("Refusing to seed: set ENVIRONMENT=development (this is for local databases only).")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == "admin@example.com").first():
            raise SystemExit("Demo data is already there. Delete the database file to start again.")
        pw = hash_password(PASSWORD)
        admin = User(full_name="Demo Admin", email="admin@example.com", password_hash=pw, role="admin", is_active=True)
        db.add(admin)
        db.flush()

        jobs = {}
        for title, company, years, desc, skills in JOBS:
            job = Job(title=title, company=company, description=desc, required_skills=skills,
                      min_experience=years, created_by=admin.id)
            db.add(job)
            db.flush()
            jobs[title] = job

        for name, email, text in CANDIDATES:
            user = User(full_name=name, email=email, password_hash=pw, role="candidate", is_active=True)
            db.add(user)
            db.flush()
            resume = Resume(
                user_id=user.id, file_name=f"{name.split()[0]}_CV.txt", file_path="demo/none",
                checksum=hashlib.sha256(text.encode()).hexdigest(), parsed_text=text,
                extracted_skills=json.dumps(extract_skills(text)), experience_years=estimate_experience(text),
                verification_status="verified",
            )
            db.add(resume)
            db.flush()
            for title in APPLY[email]:
                application = Application(user_id=user.id, job_id=jobs[title].id, resume_id=resume.id, status="submitted")
                apply_scores(application, score_application(jobs[title], resume))
                db.add(application)
        db.flush()
        # a little history so the timeline, notes, tags and withdrawn state have something to show
        for application in db.query(Application).all():
            record_event(db, application.id, "submitted")
        by_pair = {(u.email, j.title): a for a, u, j in db.query(Application, User, Job).join(User, Application.user_id == User.id).join(Job, Application.job_id == Job.id)}
        shortlisted = by_pair[("wanjiru@example.com", "Customer support lead")]
        shortlisted.status = "shortlisted"
        record_event(db, shortlisted.id, "shortlisted")
        db.add(ApplicantNote(application_id=shortlisted.id, author_id=admin.id, note="Strong team-lead background. Ask about handling an angry customer.", tags="call back,team lead"))
        withdrawn = by_pair[("david@example.com", "Customer support lead")]
        withdrawn.status = "withdrawn"
        record_event(db, withdrawn.id, "withdrawn")
        db.flush()
        for job in jobs.values():
            refresh_rankings(db, job.id)
        db.commit()
        print("Demo data created. Password for every account: " + PASSWORD)
    finally:
        db.close()


if __name__ == "__main__":
    main()
