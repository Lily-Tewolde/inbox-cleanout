"""Gmail API adapter.

Scope: gmail.modify only. It can label, archive and trash, but Google doesn't let it permanently delete,
so even a bug here can't empty your Trash. This adapter never calls messages.send or drafts.
Set up OAuth first: docs/oauth-gmail.md.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parseaddr
from pathlib import Path

from ..models import Message, Thread
from .base import MailProvider

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
HEADERS = ["From", "To", "Subject", "Date", "List-Unsubscribe", "List-Unsubscribe-Post"]
SYSTEM_LABELS = {"INBOX", "SENT", "STARRED", "UNREAD", "IMPORTANT", "DRAFT", "SPAM", "TRASH", "CHAT"}


def thread_from_api(data: dict, label_names: dict[str, str], me: list[str]) -> Thread:
    """Turn a threads.get(format='metadata') response into a Thread."""
    messages: list[Message] = []
    all_labels: set[str] = set()
    starred = in_inbox = unread = False
    trashed_count = 0
    for raw in data.get("messages", []):
        ids = set(raw.get("labelIds", []))
        all_labels |= ids
        starred |= "STARRED" in ids
        in_inbox |= "INBOX" in ids
        unread |= "UNREAD" in ids
        trashed_count += "TRASH" in ids
        headers = {h["name"]: h["value"] for h in raw.get("payload", {}).get("headers", [])}
        sender = headers.get("From", "")
        messages.append(
            Message(
                id=raw["id"],
                sender=sender,
                subject=headers.get("Subject", ""),
                date=datetime.fromtimestamp(int(raw.get("internalDate", "0")) / 1000, tz=timezone.utc),
                snippet=raw.get("snippet", ""),
                headers=headers,
                from_me="SENT" in ids or parseaddr(sender)[1].lower() in me,
            )
        )
    user_labels = sorted(
        label_names[i]
        for i in all_labels
        if i in label_names and i not in SYSTEM_LABELS and not i.startswith("CATEGORY_")
    )
    return Thread(
        id=data["id"],
        messages=messages,
        labels=user_labels,
        starred=starred,
        in_inbox=in_inbox,
        unread=unread,
        trashed=bool(messages) and trashed_count == len(messages),
    )


class GmailProvider(MailProvider):
    name = "gmail"
    kind = "gmail"

    def __init__(self, service, me: list[str], max_threads: int = 5000):
        self._svc = service
        self._me = [a.lower() for a in me]
        self._max = max_threads
        self._labels: dict[str, str] = {}  # id -> name
        self._refresh_labels()

    @classmethod
    def connect(cls, credentials_file: str | Path, token_file: str | Path, me: list[str]) -> GmailProvider:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        token_file = Path(token_file)
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES) if token_file.exists() else None
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds or not creds.valid:
            creds = InstalledAppFlow.from_client_secrets_file(str(credentials_file), SCOPES).run_local_server(port=0)
            token_file.write_text(creds.to_json(), encoding="utf-8")
            token_file.chmod(0o600)
        return cls(build("gmail", "v1", credentials=creds, cache_discovery=False), me)

    def _refresh_labels(self) -> None:
        resp = self._svc.users().labels().list(userId="me").execute()
        self._labels = {lbl["id"]: lbl["name"] for lbl in resp.get("labels", [])}

    def _label_id(self, name: str) -> str:
        for i, n in self._labels.items():
            if n == name:
                return i
        raise KeyError(name)

    def list_threads(self, *, in_inbox_only: bool = False, since: datetime | None = None) -> list[Thread]:
        q = ["-in:trash", "-in:spam"]
        if in_inbox_only:
            q.append("in:inbox")
        if since:
            q.append("after:" + since.strftime("%Y/%m/%d"))
        ids: list[str] = []
        token = None
        while len(ids) < self._max:
            resp = (
                self._svc.users().threads().list(userId="me", q=" ".join(q), maxResults=500, pageToken=token).execute()
            )
            ids += [t["id"] for t in resp.get("threads", [])]
            token = resp.get("nextPageToken")
            if not token:
                break
        return [self.get_thread(i) for i in ids[: self._max]]

    def get_thread(self, thread_id: str) -> Thread:
        data = (
            self._svc.users()
            .threads()
            .get(userId="me", id=thread_id, format="metadata", metadataHeaders=HEADERS)
            .execute()
        )
        return thread_from_api(data, self._labels, self._me)

    def _modify(self, thread_id: str, add: list[str] | None = None, remove: list[str] | None = None) -> None:
        body = {"addLabelIds": add or [], "removeLabelIds": remove or []}
        self._svc.users().threads().modify(userId="me", id=thread_id, body=body).execute()

    def ensure_label(self, label: str) -> None:
        if label in self._labels.values():
            return
        self._svc.users().labels().create(
            userId="me", body={"name": label, "labelListVisibility": "labelShow", "messageListVisibility": "show"}
        ).execute()
        self._refresh_labels()

    def add_label(self, thread_id: str, label: str) -> None:
        self._modify(thread_id, add=[self._label_id(label)])

    def archive(self, thread_id: str) -> None:
        self._modify(thread_id, remove=["INBOX"])

    def restore_to_inbox(self, thread_id: str) -> None:
        self._modify(thread_id, add=["INBOX"])

    def mark_read(self, thread_id: str) -> None:
        self._modify(thread_id, remove=["UNREAD"])

    def trash(self, thread_id: str) -> None:
        self._svc.users().threads().trash(userId="me", id=thread_id).execute()
