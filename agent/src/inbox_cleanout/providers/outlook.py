"""Outlook adapter, through Microsoft Graph.

Scope: Mail.ReadWrite only (no Mail.Send). A "thread" is an Outlook conversation. Labels are Outlook
categories, starred is a flag, archive moves to the Archive folder and trash moves to Deleted Items.
This adapter never calls the DELETE endpoint and never sends.
Set up the app registration first: docs/oauth-outlook.md.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from pathlib import Path

from ..models import Message, Thread, parse_date
from .base import MailProvider

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Mail.ReadWrite"]
FIELDS = (
    "id,conversationId,subject,from,receivedDateTime,bodyPreview,isRead,flag,categories,"
    "parentFolderId,internetMessageHeaders"
)
WELL_KNOWN = ("inbox", "archive", "deleteditems", "sentitems", "junkemail")


def message_from_graph(raw: dict, folders: dict[str, str], me: list[str]) -> tuple[Message, dict]:
    """Return the Message plus the Outlook-only facts the thread needs (folder, flag, read, categories)."""
    addr = raw.get("from", {}).get("emailAddress", {})
    sender = f"{addr.get('name', '')} <{addr.get('address', '')}>".strip()
    headers = {h["name"]: h["value"] for h in raw.get("internetMessageHeaders", []) or []}
    folder = folders.get(raw.get("parentFolderId", ""), "other")
    msg = Message(
        id=raw["id"],
        sender=sender,
        subject=raw.get("subject", "") or "",
        date=parse_date(raw["receivedDateTime"]),
        snippet=raw.get("bodyPreview", "") or "",
        headers=headers,
        from_me=folder == "sentitems" or addr.get("address", "").lower() in me,
    )
    extra = {
        "folder": folder,
        "flagged": raw.get("flag", {}).get("flagStatus") == "flagged",
        "unread": not raw.get("isRead", True),
        "categories": list(raw.get("categories", [])),
    }
    return msg, extra


def threads_from_graph(items: list[dict], folders: dict[str, str], me: list[str]) -> list[Thread]:
    convs: dict[str, list[tuple[Message, dict]]] = defaultdict(list)
    for raw in items:
        convs[raw["conversationId"]].append(message_from_graph(raw, folders, me))
    out = []
    for conv_id, pairs in convs.items():
        msgs = sorted((m for m, _ in pairs), key=lambda m: m.date)
        extras = [e for _, e in pairs]
        non_sent = [e for e in extras if e["folder"] != "sentitems"]
        out.append(
            Thread(
                id=conv_id,
                messages=msgs,
                labels=sorted({c for e in extras for c in e["categories"]}),
                starred=any(e["flagged"] for e in extras),
                in_inbox=any(e["folder"] == "inbox" for e in extras),
                unread=any(e["unread"] for e in extras),
                trashed=bool(non_sent) and all(e["folder"] == "deleteditems" for e in non_sent),
            )
        )
    return out


class _Http:
    def __init__(self, token: str):
        import requests

        self._s = requests.Session()
        self._s.headers["Authorization"] = f"Bearer {token}"

    def get(self, url: str, params: dict | None = None) -> dict:
        r = self._s.get(url if url.startswith("http") else GRAPH + url, params=params, timeout=60)
        r.raise_for_status()
        return r.json()

    def post(self, url: str, json: dict) -> dict:
        r = self._s.post(GRAPH + url, json=json, timeout=60)
        r.raise_for_status()
        return r.json() if r.content else {}

    def patch(self, url: str, json: dict) -> dict:
        r = self._s.patch(GRAPH + url, json=json, timeout=60)
        r.raise_for_status()
        return r.json() if r.content else {}


class OutlookProvider(MailProvider):
    name = "outlook"
    kind = "outlook"

    def __init__(self, http, me: list[str], max_messages: int = 20000):
        self._http = http
        self._me = [a.lower() for a in me]
        self._max = max_messages
        self._folders: dict[str, str] = {}  # folder id -> well-known name
        for name in WELL_KNOWN:
            try:
                self._folders[http.get(f"/me/mailFolders/{name}")["id"]] = name
            except Exception:  # some accounts have no Archive folder until first use
                continue

    @classmethod
    def connect(cls, client_id: str, token_cache: str | Path, me: list[str], tenant: str = "common") -> OutlookProvider:
        import msal

        cache = msal.SerializableTokenCache()
        token_cache = Path(token_cache)
        if token_cache.exists():
            cache.deserialize(token_cache.read_text(encoding="utf-8"))
        app = msal.PublicClientApplication(
            client_id, authority=f"https://login.microsoftonline.com/{tenant}", token_cache=cache
        )
        accounts = app.get_accounts()
        result = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
        if not result:
            flow = app.initiate_device_flow(scopes=SCOPES)
            print(flow["message"])
            result = app.acquire_token_by_device_flow(flow)
        if "access_token" not in result:
            raise RuntimeError(result.get("error_description", "sign-in failed"))
        if cache.has_state_changed:
            token_cache.write_text(cache.serialize(), encoding="utf-8")
            token_cache.chmod(0o600)
        return cls(_Http(result["access_token"]), me)

    def _messages(self, params: dict) -> list[dict]:
        items: list[dict] = []
        url: str = "/me/messages"
        p: dict | None = {"$select": FIELDS, "$top": "100", **params}
        while url and len(items) < self._max:
            resp = self._http.get(url, p)
            items += resp.get("value", [])
            url, p = resp.get("@odata.nextLink", ""), None
        return items

    def list_threads(self, *, in_inbox_only: bool = False, since: datetime | None = None) -> list[Thread]:
        params = {}
        if since:
            params["$filter"] = f"receivedDateTime ge {since.strftime('%Y-%m-%dT%H:%M:%SZ')}"
        threads = threads_from_graph(self._messages(params), self._folders, self._me)
        return [t for t in threads if not t.trashed and (t.in_inbox or not in_inbox_only)]

    def get_thread(self, thread_id: str) -> Thread:
        found = threads_from_graph(
            self._messages({"$filter": f"conversationId eq '{thread_id}'"}), self._folders, self._me
        )
        if not found:
            raise KeyError(thread_id)
        return found[0]

    def _raw(self, thread_id: str) -> list[dict]:
        return self._messages({"$filter": f"conversationId eq '{thread_id}'"})

    def _folder(self, raw: dict) -> str:
        return self._folders.get(raw.get("parentFolderId", ""), "other")

    def _move(self, thread_id: str, from_folders: set[str], to: str) -> None:
        for raw in self._raw(thread_id):
            if self._folder(raw) in from_folders:
                self._http.post(f"/me/messages/{raw['id']}/move", {"destinationId": to})

    def ensure_label(self, label: str) -> None:
        existing = self._http.get("/me/outlook/masterCategories").get("value", [])
        if label not in {c["displayName"] for c in existing}:
            self._http.post("/me/outlook/masterCategories", {"displayName": label, "color": "preset0"})

    def add_label(self, thread_id: str, label: str) -> None:
        for raw in self._raw(thread_id):
            cats = list(raw.get("categories", []))
            if label not in cats:
                self._http.patch(f"/me/messages/{raw['id']}", {"categories": cats + [label]})

    def archive(self, thread_id: str) -> None:
        self._move(thread_id, {"inbox"}, "archive")

    def restore_to_inbox(self, thread_id: str) -> None:
        self._move(thread_id, {"archive"}, "inbox")

    def mark_read(self, thread_id: str) -> None:
        for raw in self._raw(thread_id):
            if not raw.get("isRead", True):
                self._http.patch(f"/me/messages/{raw['id']}", {"isRead": True})

    def trash(self, thread_id: str) -> None:
        # Your own sent copies stay in Sent Items; only received mail goes to Deleted Items.
        self._move(thread_id, {"inbox", "archive", "other", "junkemail"}, "deleteditems")
