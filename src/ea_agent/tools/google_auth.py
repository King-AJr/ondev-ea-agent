"""Shared Google OAuth2 helper used by Gmail and Calendar tools.

Both tools authenticate the same way — a one-time OAuth flow gives us a
refresh token (stored in .env), and this module exchanges it for a short-lived
access token on every request. The refresh is handled automatically by the
Google auth library.
"""

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from ea_agent.core.config import get_settings

# The scopes our app needs across Gmail and Calendar.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


def get_google_credentials() -> Credentials:
    """Return refreshed Google OAuth2 credentials built from the .env refresh token.

    The first time this is called it exchanges the refresh token for a new
    access token. Subsequent calls within the same process reuse the same
    object (the library handles refresh automatically when the token expires).
    """
    settings = get_settings()
    creds = Credentials(
        token=None,
        refresh_token=settings.google_refresh_token,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return creds
