"""Generate an ICS payload only after explicit confirmation."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def create_calendar_ics(sessions: list[dict[str, Any]], *, confirmed: bool = False) -> str:
    if not confirmed:
        raise PermissionError("Explicit user confirmation is required before ICS export")
    validate_sessions(sessions)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//RunPilot AI//FR", "CALSCALE:GREGORIAN"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for session in sessions:
        start = datetime.fromisoformat(session["start"])
        end = datetime.fromisoformat(session["end"])
        lines += ["BEGIN:VEVENT", f"UID:{uuid4()}@runpilot.local", f"DTSTAMP:{stamp}",
                  f"DTSTART:{start.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                  f"DTEND:{end.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                  f"SUMMARY:{_escape(session['title'].strip())}",
                  f"DESCRIPTION:{_escape(str(session.get('description', '')))}", "END:VEVENT"]
    return "\r\n".join(lines + ["END:VCALENDAR", ""])


def validate_sessions(sessions: list[dict[str, Any]]) -> None:
    """Validate an ICS preview without authorizing or creating an export."""
    if not isinstance(sessions, list) or not 1 <= len(sessions) <= 100:
        raise ValueError("sessions must contain 1 to 100 entries")
    for session in sessions:
        if not isinstance(session, dict) or not isinstance(session.get("title"), str) or not session["title"].strip():
            raise ValueError("each session needs a nonempty title")
        try:
            start = datetime.fromisoformat(session["start"])
            end = datetime.fromisoformat(session["end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("sessions need ISO start and end datetimes") from exc
        if start.tzinfo is None or end.tzinfo is None or end <= start:
            raise ValueError("session datetimes need timezone offsets and end after start")
        if len(session["title"]) > 200 or len(str(session.get("description", ""))) > 2000:
            raise ValueError("session title or description is too long")
