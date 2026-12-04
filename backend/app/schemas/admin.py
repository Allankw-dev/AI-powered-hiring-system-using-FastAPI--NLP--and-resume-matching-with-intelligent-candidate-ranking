from pydantic import BaseModel, Field, field_validator

from app.core.sanitize import clean_line, clean_text, strip_controls


class CandidateEmailRequest(BaseModel):
    application_id: int = Field(gt=0)
    subject: str = Field(min_length=1, max_length=200)
    message_body: str = Field(min_length=1, max_length=5000)

    @field_validator("subject")
    @classmethod
    def subject_is_one_clean_line(cls, v: str) -> str:
        # Line breaks in a subject are how email header injection works ("Bcc: ...").
        v = clean_line(v)
        if not v:
            raise ValueError("Subject cannot be empty")
        return v

    @field_validator("message_body")
    @classmethod
    def body_has_no_control_chars(cls, v: str) -> str:
        v = strip_controls(v)
        if not v:
            raise ValueError("Message cannot be empty")
        return v


class NoteCreate(BaseModel):
    note: str = Field(min_length=1, max_length=1000)
    tags: str = Field(default="", max_length=200)

    @field_validator("note")
    @classmethod
    def note_is_clean_text(cls, v: str) -> str:
        v = clean_text(v)
        if not v:
            raise ValueError("Note cannot be empty")
        return v

    @field_validator("tags")
    @classmethod
    def tags_are_short_clean_words(cls, v: str) -> str:
        seen, out = set(), []
        for raw in v.split(","):
            tag = clean_line(raw)[:24].strip()
            if tag and tag.lower() not in seen:
                seen.add(tag.lower())
                out.append(tag)
        if len(out) > 5:
            raise ValueError("Use at most 5 tags")
        return ",".join(out)
