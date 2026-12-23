"""Mailbox adapters. Gmail and Outlook import their SDKs only when you connect, so tests need no network."""

from .base import MailProvider
from .fake import FakeProvider

__all__ = ["MailProvider", "FakeProvider"]
