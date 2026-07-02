"""Gmail tools — used by the Email Agent (Module 7).

Read and draft actions run automatically.
Sending an email is GUARDRAIL-protected: the tool returns an approval request
string instead of sending. Module 9 replaces this with a LangGraph interrupt.
"""

import base64
from email.mime.text import MIMEText

from googleapiclient.discovery import build
from langchain_core.tools import tool

from ea_agent.tools.google_auth import get_google_credentials


def _gmail_service():
    """Build and return an authenticated Gmail API service client."""
    return build("gmail", "v1", credentials=get_google_credentials())


@tool
def list_emails(query: str = "is:unread", max_results: int = 10) -> str:
    """Search Gmail and return a summary list of matching emails.

    Args:
        query: Gmail search query, e.g. 'is:unread', 'from:boss@company.com',
               'subject:invoice'. Defaults to unread messages.
        max_results: maximum number of emails to return (default 10).
    """
    service = _gmail_service()
    result = service.users().messages().list(userId="me", q=query, maxResults=max_results).execute()

    messages = result.get("messages", [])
    if not messages:
        return "No emails found matching that query."

    summaries = []
    for msg in messages:
        detail = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=msg["id"],
                format="metadata",
                metadataHeaders=["From", "Subject", "Date"],
            )
            .execute()
        )
        headers = {h["name"]: h["value"] for h in detail["payload"]["headers"]}
        snippet = detail.get("snippet", "")[:120]
        summaries.append(
            f"ID: {msg['id']}\n"
            f"From: {headers.get('From', 'Unknown')}\n"
            f"Subject: {headers.get('Subject', '(no subject)')}\n"
            f"Date: {headers.get('Date', '')}\n"
            f"Preview: {snippet}"
        )

    return "\n\n---\n\n".join(summaries)


@tool
def get_email(message_id: str) -> str:
    """Fetch the full content of a specific email by its ID.

    Args:
        message_id: the Gmail message ID returned by list_emails.
    """
    service = _gmail_service()
    msg = service.users().messages().get(userId="me", id=message_id, format="full").execute()

    headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
    body = ""

    parts = msg["payload"].get("parts", [])
    if parts:
        for part in parts:
            if part["mimeType"] == "text/plain":
                data = part["body"].get("data", "")
                body = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
                break
    else:
        data = msg["payload"]["body"].get("data", "")
        body = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")

    return (
        f"From: {headers.get('From', 'Unknown')}\n"
        f"To: {headers.get('To', '')}\n"
        f"Subject: {headers.get('Subject', '(no subject)')}\n"
        f"Date: {headers.get('Date', '')}\n\n"
        f"{body.strip()}"
    )


@tool
def create_draft_reply(thread_id: str, to: str, subject: str, body: str) -> str:
    """Create a draft reply to an email thread (does NOT send it).

    This action is auto-allowed — drafts are never sent without explicit
    approval. The draft is saved in Gmail and can be reviewed before sending.

    Args:
        thread_id: the Gmail thread ID to reply to.
        to: recipient email address.
        subject: email subject line.
        body: plain text body of the reply.
    """
    service = _gmail_service()
    mime_message = MIMEText(body)
    mime_message["to"] = to
    mime_message["subject"] = subject
    raw = base64.urlsafe_b64encode(mime_message.as_bytes()).decode()

    draft = (
        service.users()
        .drafts()
        .create(
            userId="me",
            body={"message": {"threadId": thread_id, "raw": raw}},
        )
        .execute()
    )

    return (
        f"Draft created successfully. Draft ID: {draft['id']}. Review it in Gmail before sending."  # noqa: E501
    )


@tool
def send_email(to: str, subject: str, body: str, approved: bool = False) -> str:
    """Send an email. GUARDRAIL: requires explicit human approval before sending.

    When approved=False (default) this tool returns a description of what
    would be sent and waits. Set approved=True only after the user has
    confirmed they want this email sent. Module 9 automates this gate with a
    LangGraph interrupt.

    Args:
        to: recipient email address.
        subject: email subject line.
        body: plain text body of the email.
        approved: must be True for the email to actually be sent.
    """
    if not approved:
        return (
            f"APPROVAL_REQUIRED — Email not sent.\n"
            f"To: {to}\nSubject: {subject}\nBody preview: {body[:200]}\n\n"
            f"Please confirm you want to send this email before I proceed."
        )

    service = _gmail_service()
    mime_message = MIMEText(body)
    mime_message["to"] = to
    mime_message["subject"] = subject
    raw = base64.urlsafe_b64encode(mime_message.as_bytes()).decode()

    sent = service.users().messages().send(userId="me", body={"raw": raw}).execute()

    return f"Email sent successfully. Message ID: {sent['id']}"
