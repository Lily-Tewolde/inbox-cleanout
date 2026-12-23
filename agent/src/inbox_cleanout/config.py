"""Loads and checks the YAML config. Anything unknown or unsafe fails loudly before any mail is read."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ACTIONS = ("label", "skip_inbox", "trash", "none")
MATCH_KEYS = (
    "from_addresses",
    "from_domains",
    "from_local_parts",
    "subject_any",
    "body_any",
    "has_header",
)


class ConfigError(ValueError):
    pass


@dataclass
class Match:
    from_addresses: list[str] = field(default_factory=list)
    from_domains: list[str] = field(default_factory=list)
    from_local_parts: list[str] = field(default_factory=list)
    subject_any: list[str] = field(default_factory=list)
    body_any: list[str] = field(default_factory=list)
    has_header: list[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not any(getattr(self, k) for k in MATCH_KEYS)


@dataclass
class Category:
    name: str
    label: str
    action: str
    match: Match
    except_any: list[str] = field(default_factory=list)
    mark_read: bool = False
    auto_approve: bool = False


@dataclass
class Protect:
    starred: bool = True
    user_labels: bool = True
    sent_by_me: bool = True
    keep_labels: list[str] = field(default_factory=list)
    recent_days: int = 14


@dataclass
class Archive:
    enabled: bool = True
    older_than_days: int = 90
    exclude_labels: list[str] = field(default_factory=list)


@dataclass
class Config:
    me: list[str]
    categories: list[Category]
    protect: Protect = field(default_factory=Protect)
    archive: Archive = field(default_factory=Archive)
    shared_senders: list[str] = field(default_factory=list)
    discover_min_group: int = 3
    sweep_window_days: int = 7
    sweep_auto_archive_old: bool = False

    @property
    def managed_labels(self) -> set[str]:
        return {c.label for c in self.categories}

    def category(self, name: str) -> Category:
        for c in self.categories:
            if c.name == name:
                return c
        raise KeyError(name)


def _as_list(value: Any, where: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return list(value)
    raise ConfigError(f"{where} must be a string or a list of strings")


def _forbid_unknown(data: dict, allowed: set[str], where: str) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ConfigError(f"unknown key(s) in {where}: {', '.join(sorted(unknown))}")


def parse_config(data: dict) -> Config:
    if not isinstance(data, dict):
        raise ConfigError("config must be a mapping")
    _forbid_unknown(
        data,
        {"me", "categories", "protect", "archive", "shared_senders", "discover", "sweep"},
        "config",
    )
    me = [a.lower() for a in _as_list(data.get("me"), "me")]
    if not me:
        raise ConfigError("'me' must list your own address(es), so threads you wrote in are protected")

    p = data.get("protect") or {}
    _forbid_unknown(p, {"starred", "user_labels", "sent_by_me", "keep_labels", "recent_days"}, "protect")
    protect = Protect(
        starred=bool(p.get("starred", True)),
        user_labels=bool(p.get("user_labels", True)),
        sent_by_me=bool(p.get("sent_by_me", True)),
        keep_labels=_as_list(p.get("keep_labels"), "protect.keep_labels"),
        recent_days=int(p.get("recent_days", 14)),
    )
    if not protect.sent_by_me:
        raise ConfigError("protect.sent_by_me can't be turned off: a thread you wrote in is never trashed or archived")

    a = data.get("archive") or {}
    _forbid_unknown(a, {"enabled", "older_than_days", "exclude_labels"}, "archive")
    archive = Archive(
        enabled=bool(a.get("enabled", True)),
        older_than_days=int(a.get("older_than_days", 90)),
        exclude_labels=_as_list(a.get("exclude_labels"), "archive.exclude_labels"),
    )
    if archive.older_than_days < protect.recent_days:
        raise ConfigError("archive.older_than_days must be at least protect.recent_days")

    categories: list[Category] = []
    seen: set[str] = set()
    for i, raw in enumerate(data.get("categories") or []):
        where = f"categories[{i}]"
        if not isinstance(raw, dict) or "name" not in raw:
            raise ConfigError(f"{where} needs a name")
        _forbid_unknown(
            raw,
            {"name", "label", "action", "match", "except_any", "mark_read", "auto_approve"},
            where,
        )
        name = str(raw["name"])
        if name in seen:
            raise ConfigError(f"category {name!r} is listed twice")
        seen.add(name)
        action = raw.get("action", "label")
        if action not in ACTIONS:
            raise ConfigError(f"{where}.action must be one of {', '.join(ACTIONS)} (there is no delete)")
        m = raw.get("match") or {}
        _forbid_unknown(m, set(MATCH_KEYS), f"{where}.match")
        match = Match(**{k: _as_list(m.get(k), f"{where}.match.{k}") for k in MATCH_KEYS})
        match.from_addresses = [x.lower() for x in match.from_addresses]
        match.from_domains = [x.lower().lstrip("@") for x in match.from_domains]
        match.from_local_parts = [x.lower() for x in match.from_local_parts]
        if match.is_empty():
            raise ConfigError(f"{where}.match is empty, so it would match everything")
        categories.append(
            Category(
                name=name,
                label=str(raw.get("label") or name),
                action=action,
                match=match,
                except_any=_as_list(raw.get("except_any"), f"{where}.except_any"),
                mark_read=bool(raw.get("mark_read", False)),
                auto_approve=bool(raw.get("auto_approve", False)),
            )
        )

    d = data.get("discover") or {}
    _forbid_unknown(d, {"min_group_size"}, "discover")
    s = data.get("sweep") or {}
    _forbid_unknown(s, {"window_days", "auto_archive_old"}, "sweep")
    return Config(
        me=me,
        categories=categories,
        protect=protect,
        archive=archive,
        shared_senders=[x.lower() for x in _as_list(data.get("shared_senders"), "shared_senders")],
        discover_min_group=int(d.get("min_group_size", 3)),
        sweep_window_days=int(s.get("window_days", 7)),
        sweep_auto_archive_old=bool(s.get("auto_archive_old", False)),
    )


def load_config(path: str | Path) -> Config:
    with open(path, encoding="utf-8") as fh:
        return parse_config(yaml.safe_load(fh) or {})
