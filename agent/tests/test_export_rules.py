import xml.etree.ElementTree as ET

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
    assert apps["shouldArchive"] == "true" and apps["shouldMarkAsRead"] == "true"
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
    assert dev.action == "Move to folder: Dev notifications"
    text = outlook_instructions(rules, blocked)
    assert "Junk email > Blocked senders and domains" in text and "Left off on purpose" in text
