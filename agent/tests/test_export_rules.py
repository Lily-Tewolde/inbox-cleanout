import re
import xml.etree.ElementTree as ET

import pytest
from inbox_cleanout.export_rules import (
    gmail_filters,
    gmail_filters_xml,
    gmail_instructions,
    outlook_instructions,
    outlook_rules,
)

APPS = "{http://schemas.google.com/apps/2006}property"


def test_gmail_xml_is_valid_and_matches_filters(config):
    filters = gmail_filters(config)
    root = ET.fromstring(gmail_filters_xml(filters))
    entries = root.findall("{http://www.w3.org/2005/Atom}entry")
    assert len(entries) == len(filters)
    props = [{p.get("name"): p.get("value") for p in e.findall(APPS)} for e in entries]
    apps = next(p for p in props if p.get("label") == "Applications Sent")
    assert "shouldArchive" not in apps and "shouldMarkAsRead" not in apps  # label only: see may_hide
    assert "unfortunately" in apps["doesNotHaveTheWord"] and '"not moving forward"' in apps["doesNotHaveTheWord"]
    assert any(p.get("shouldTrash") == "true" and "dmarc" in p.get("from", "") for p in props)
    # nothing in the export can permanently delete, forward or never-spam
    for p in props:
        assert set(p) <= {
            "from",
            "hasTheWord",
            "doesNotHaveTheWord",
            "label",
            "shouldArchive",
            "shouldMarkAsRead",
            "shouldTrash",
        }


def test_gmail_query_negates_doesnt_have(config):
    f = next(f for f in gmail_filters(config) if f.category == "Applications Sent")
    assert f.query().count("-{") == 1 and "unfortunately" in f.query()


def test_gmail_instructions_name_the_settings_path(config):
    text = gmail_instructions(gmail_filters(config))
    assert "Settings (gear) > See all settings > Filters and Blocked Addresses" in text
    assert "Leave 'Also apply filter to matching conversations'" in text and "unticked" in text


def test_outlook_rules_and_blocklist(config):
    rules, blocked = outlook_rules(config)
    ads = next(r for r in rules if r.name.startswith("Ads"))
    assert ads.action == "Move to Deleted Items"
    assert "fooddelivery.example" not in ads.senders and ads.left_off == ["orders@fooddelivery.example"]
    assert blocked == ["deals.shop.example", "news.brand.example"]
    dev = next(r for r in rules if r.name.startswith("Dev"))
    assert dev.action == "Categorize: Dev notifications"  # a whole domain also sends receipts and alerts
    assert "receipt" in ads.except_words
    text = outlook_instructions(rules, blocked)
    assert "Junk email > Blocked senders and domains" in text and "Left off on purpose" in text


def _hits(f, sender, text):
    """Gmail's matching for one new message: sender, has the words, doesn't have the words."""
    text = text.lower()
    from_ok = not f.from_ or any(t.lower() in sender for t in f.from_.split(" OR "))
    words = [w for a, b in re.findall(r'"([^"]+)"|([^\s{}"]+)', f.has_words) if not (w := a or b).startswith("-")]
    blocked = [a or b for a, b in re.findall(r'"([^"]+)"|([^\s{}"]+)', f.doesnt_have)]
    has_ok = not words or any(w.lower() in text for w in words)
    left_off = f"-from:{sender}" in f.has_words
    return from_ok and has_ok and not left_off and not any(b.lower() in text for b in blocked)


@pytest.mark.parametrize(
    "sender, text",
    [
        # rejections in words nobody listed, and an invite that opens like an acknowledgement
        ("careers@northwind.example", "Thank you for applying. We chose to go in a different direction."),
        ("jobs@contoso.example", "Thanks for applying. We picked someone whose background is a closer match."),
        ("talent@tailspin.example", "Thank you for applying! We'd love to set up an interview this week."),
        # receipts and alerts from senders whose other mail is noise
        ("billing@github.com", "Your receipt from GitHub"),
        ("alerts@cloudflare.com", "New sign-in from a new device"),
        ("orders@deals.shop.example", "Order confirmation: your order is on its way"),
        ("orders@fooddelivery.example", "Your order from last night"),
        ("pharmacy@health.example", "Your prescription is ready for pickup. Pickup code 4821"),
    ],
)
def test_no_filter_hides_new_mail_that_matters(config, sender, text):
    for f in gmail_filters(config):
        if f.skip_inbox or f.mark_read or f.trash:
            assert not _hits(f, sender, text), f"{f.category} would hide: {text}"


def test_filters_still_clear_the_noise(config):
    trash = [f for f in gmail_filters(config) if f.trash]
    assert any(_hits(f, "news@deals.shop.example", "Big weekend sale") for f in trash)
    assert any(_hits(f, "noreply-dmarc-support@mail.example", "Report domain: example.com") for f in trash)
