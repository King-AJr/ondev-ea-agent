"""Google Calendar tools — used by the Calendar Agent (Module 7/9).

Read actions (listing events, checking availability) run automatically.
Creating or updating events is GUARDRAIL-protected via LangGraph interrupt()
(Module 9): the graph pauses until the user approves or rejects the action.
"""

from datetime import UTC, datetime, timedelta

from googleapiclient.discovery import build
from langchain_core.tools import tool
from langgraph.types import interrupt

from ea_agent.tools.google_auth import get_google_credentials


def _calendar_service():
    """Build and return an authenticated Calendar API service client."""
    return build("calendar", "v3", credentials=get_google_credentials())


@tool
def get_todays_events() -> str:
    """Return all calendar events scheduled for today.

    Useful for the morning briefing and daily agenda requests.
    """
    service = _calendar_service()
    now = datetime.now(UTC)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = start_of_day + timedelta(days=1)

    events_result = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=start_of_day.isoformat(),
            timeMax=end_of_day.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    events = events_result.get("items", [])
    if not events:
        return "No events scheduled for today."

    lines = [f"Today's schedule — {now.strftime('%A, %B %d %Y')}:\n"]
    for event in events:
        start = event["start"].get("dateTime", event["start"].get("date", ""))
        end = event["end"].get("dateTime", event["end"].get("date", ""))
        title = event.get("summary", "(no title)")
        location = event.get("location", "")
        attendees = [a["email"] for a in event.get("attendees", [])]

        start_fmt = _fmt_time(start)
        end_fmt = _fmt_time(end)
        line = f"  • {start_fmt} – {end_fmt}  |  {title}"
        if location:
            line += f"  |  {location}"
        if attendees:
            line += f"\n    Attendees: {', '.join(attendees)}"
        lines.append(line)

    return "\n".join(lines)


@tool
def get_upcoming_events(days: int = 7) -> str:
    """Return calendar events for the next N days.

    Args:
        days: how many days ahead to look (default 7).
    """
    service = _calendar_service()
    now = datetime.now(UTC)
    until = now + timedelta(days=days)

    events_result = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=now.isoformat(),
            timeMax=until.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    events = events_result.get("items", [])
    if not events:
        return f"No events in the next {days} days."

    lines = [f"Upcoming events (next {days} days):\n"]
    for event in events:
        start = event["start"].get("dateTime", event["start"].get("date", ""))
        title = event.get("summary", "(no title)")
        start_fmt = _fmt_datetime(start)
        lines.append(f"  • {start_fmt}  |  {title}")

    return "\n".join(lines)


@tool
def find_free_slots(date: str, duration_minutes: int = 60) -> str:
    """Find available (free) time slots on a given date.

    Args:
        date: the date to check in YYYY-MM-DD format.
        duration_minutes: minimum slot length needed in minutes (default 60).
    """
    service = _calendar_service()
    target = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC)
    start_of_day = target.replace(hour=8, minute=0, second=0)
    end_of_day = target.replace(hour=18, minute=0, second=0)

    events_result = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=start_of_day.isoformat(),
            timeMax=end_of_day.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    events = events_result.get("items", [])
    busy = [
        (
            datetime.fromisoformat(e["start"].get("dateTime", start_of_day.isoformat())),
            datetime.fromisoformat(e["end"].get("dateTime", end_of_day.isoformat())),
        )
        for e in events
        if "dateTime" in e["start"]
    ]

    free_slots = []
    cursor = start_of_day
    for b_start, b_end in sorted(busy):
        if cursor + timedelta(minutes=duration_minutes) <= b_start:
            slot = f"  • {_fmt_time(cursor.isoformat())} – {_fmt_time(b_start.isoformat())}"
            free_slots.append(slot)
        cursor = max(cursor, b_end)
    if cursor + timedelta(minutes=duration_minutes) <= end_of_day:
        slot = f"  • {_fmt_time(cursor.isoformat())} – {_fmt_time(end_of_day.isoformat())}"
        free_slots.append(slot)

    if not free_slots:
        return f"No free slots of {duration_minutes}+ minutes found on {date}."

    return f"Free slots on {date} ({duration_minutes}+ min):\n" + "\n".join(free_slots)


@tool
def create_event(
    title: str,
    start_time: str,
    end_time: str,
    description: str = "",
) -> str:
    """Create a new calendar event. GUARDRAIL: pauses for human approval via interrupt.

    The graph pauses here and resumes only after the user approves via
    POST /approvals/{id}/approve. Rejection cancels the event creation.

    Args:
        title: event title/summary.
        start_time: start in ISO 8601 format, e.g. '2025-07-15T09:00:00+01:00'.
        end_time: end in ISO 8601 format.
        description: optional event description or agenda.
    """
    decision = interrupt({
        "action_type": "create_event",
        "description": f"Create calendar event: '{title}' from {start_time} to {end_time}",
        "details": {"title": title, "start_time": start_time, "end_time": end_time, "description": description},
    })

    if not decision.get("approved"):
        return "Calendar event not created — action was rejected by the user."

    service = _calendar_service()
    event = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start_time},
        "end": {"dateTime": end_time},
    }
    created = service.events().insert(calendarId="primary", body=event).execute()
    return f"Event created: '{title}' on {start_time}. Event ID: {created['id']}"


def _fmt_time(iso: str) -> str:
    """Format an ISO datetime string to HH:MM."""
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M")
    except ValueError:
        return iso


def _fmt_datetime(iso: str) -> str:
    """Format an ISO datetime string to 'Mon DD HH:MM'."""
    try:
        return datetime.fromisoformat(iso).strftime("%a %b %d  %H:%M")
    except ValueError:
        return iso
