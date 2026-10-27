"""Shared API pieces: the LLM dependency and the deterministic chat reply."""
import os

from app.db.store import SupabaseStore
from app.schema import ExtractedProfile
from app.services import validator
from app.services.extractor import DeepSeekClient
from app import config


def get_llm():
    """The production LLM, or None when no key is configured (tests override this dependency)."""
    return DeepSeekClient() if config.DEEPSEEK_API_KEY else None


def turn_state(profile: ExtractedProfile, extra_rejected: dict | None = None, changed: list | None = None) -> dict:
    """Validate a profile after new answers: clear error fields, collect warnings, choose the next questions."""
    issues = validator.validate(profile)
    profile, cleared = validator.apply_errors(profile, issues)
    questions = validator.follow_up(profile)
    complete = profile.is_complete()
    optional = validator.optional_questions(profile) if complete else []
    lines = []
    if changed:
        lines.append("I updated your earlier answer for: " + ", ".join(f.replace("_", " ") for f in changed) + ".")
    if extra_rejected:
        lines.append("I could not use these answers, so please say them again: " + ", ".join(f.replace("_", " ") for f in extra_rejected) + ".")
    for i in issues:
        lines.append(i.message)
    if questions:
        lines.append(questions[0]["question"] if len(questions) == 1 else "A few more questions: " + " ".join(f"({n}) {q['question']}" for n, q in enumerate(questions, 1)))
    elif complete:
        lines.append("I have everything I need. Please check your answers and confirm to see your footprint.")
        if optional:
            lines.append("You can also answer optional questions to refine the estimate, or skip them.")
    return {
        "profile": profile, "issues": [{"severity": i.severity, "fields": list(i.fields), "code": i.code, "message": i.message} for i in issues],
        "cleared_fields": cleared, "questions": questions, "optional_questions": optional, "complete": complete,
        "missing_required": profile.missing_required(), "reply": " ".join(lines),
    }


_store = None


def get_store():
    """The Supabase store, or None when it is not configured or switched off (ECODIALOGUE_PERSIST=0, used by tests)."""
    global _store
    if os.getenv("ECODIALOGUE_PERSIST", "1") == "0" or not (config.SUPABASE_URL and config.SUPABASE_SERVICE_ROLE_KEY):
        return None
    if _store is None:
        _store = SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_ROLE_KEY)
    return _store
