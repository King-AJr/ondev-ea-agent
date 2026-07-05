"""One-time OAuth2 script to obtain a Google refresh token.

Run this script once, follow the prompts, then paste the new
GOOGLE_REFRESH_TOKEN value into your .env file.

Usage:
    python scripts/get_google_token.py
"""

import urllib.parse
import sys

# ---------------------------------------------------------------------------
# Load credentials from .env via pydantic-settings
# ---------------------------------------------------------------------------
try:
    from ea_agent.core.config import get_settings
    settings = get_settings()
    CLIENT_ID = settings.google_client_id
    CLIENT_SECRET = settings.google_client_secret
except Exception:
    # Fallback: read .env directly so the script can run standalone
    from pathlib import Path
    env = {}
    for line in Path(".env").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            env[k.strip()] = v.strip().strip('"').strip("'")
    CLIENT_ID = env.get("GOOGLE_CLIENT_ID", "")
    CLIENT_SECRET = env.get("GOOGLE_CLIENT_SECRET", "")

if not CLIENT_ID or not CLIENT_SECRET:
    print("ERROR: GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be set in .env")
    sys.exit(1)

REDIRECT_URI = "https://ea.1808labs.com/integrations/google/callback"

SCOPES = " ".join([
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
])

# ---------------------------------------------------------------------------
# Step 1: Generate the authorization URL
# ---------------------------------------------------------------------------
params = {
    "client_id": CLIENT_ID,
    "redirect_uri": REDIRECT_URI,
    "response_type": "code",
    "scope": SCOPES,
    "access_type": "offline",
    "prompt": "consent",  # forces Google to issue a new refresh_token
}

auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)

print("\n" + "=" * 70)
print("STEP 1 — Open this URL in your browser:")
print("=" * 70)
print(auth_url)
print("=" * 70)
print("\nAfter authorizing, Google will redirect you to:")
print(f"  {REDIRECT_URI}?code=<AUTH_CODE>&...")
print("\nCopy the FULL redirect URL from your browser address bar.")

# ---------------------------------------------------------------------------
# Step 2: Exchange the code for tokens
# ---------------------------------------------------------------------------
callback_url = input("\nPaste the full callback URL here: ").strip()

parsed = urllib.parse.urlparse(callback_url)
query = urllib.parse.parse_qs(parsed.query)

if "code" not in query:
    print("\nERROR: No 'code' found in that URL. Make sure you copied the full redirect URL.")
    sys.exit(1)

auth_code = query["code"][0]
print(f"\nExtracted code: {auth_code[:20]}...")

# ---------------------------------------------------------------------------
# Step 3: POST to token endpoint
# ---------------------------------------------------------------------------
import urllib.request
import json

token_data = urllib.parse.urlencode({
    "code": auth_code,
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "redirect_uri": REDIRECT_URI,
    "grant_type": "authorization_code",
}).encode()

req = urllib.request.Request(
    "https://oauth2.googleapis.com/token",
    data=token_data,
    method="POST",
)
req.add_header("Content-Type", "application/x-www-form-urlencoded")

try:
    with urllib.request.urlopen(req) as resp:
        tokens = json.loads(resp.read())
except urllib.error.HTTPError as e:
    error_body = json.loads(e.read())
    print(f"\nERROR from Google: {error_body}")
    sys.exit(1)

refresh_token = tokens.get("refresh_token")

if not refresh_token:
    print("\nERROR: Google did not return a refresh_token.")
    print("This can happen if the account already has an active token for this app.")
    print("Go to https://myaccount.google.com/permissions, revoke this app, then run this script again.")
    print(f"\nFull response: {tokens}")
    sys.exit(1)

print("\n" + "=" * 70)
print("SUCCESS! Add this to your .env file:")
print("=" * 70)
print(f"GOOGLE_REFRESH_TOKEN={refresh_token}")
print("=" * 70)
