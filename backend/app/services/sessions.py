"""In-memory session store. Holds the conversation state between requests.

This is the stand-in for Supabase until the project exists (database/migrations/0001_init.sql). Sessions
contain no names or contact details, only the answers the user gave, and can be deleted on request.
"""
import threading
import time
import uuid
from dataclasses import dataclass, field

from app.schema import ExtractedProfile


@dataclass
class Session:
    id: str
    created: float = field(default_factory=time.time)
    profile: ExtractedProfile = field(default_factory=ExtractedProfile)
    history: list = field(default_factory=list)      # [{"role", "content", "ts"}]
    result: dict | None = None                        # last confirmed analysis


class SessionStore:
    def __init__(self, max_sessions: int = 5000):
        self._s: dict = {}
        self._lock = threading.Lock()
        self.max_sessions = max_sessions

    def get_or_create(self, session_id: str | None = None) -> Session:
        with self._lock:
            if session_id and session_id in self._s:
                return self._s[session_id]
            if len(self._s) >= self.max_sessions:      # drop the oldest rather than grow without limit
                oldest = min(self._s.values(), key=lambda s: s.created)
                del self._s[oldest.id]
            s = Session(id=session_id or uuid.uuid4().hex)
            self._s[s.id] = s
            return s

    def get(self, session_id: str):
        return self._s.get(session_id)

    def delete(self, session_id: str) -> bool:
        with self._lock:
            return self._s.pop(session_id, None) is not None

    def __len__(self):
        return len(self._s)


store = SessionStore()
