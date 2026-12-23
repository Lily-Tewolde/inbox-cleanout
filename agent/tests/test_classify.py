from conftest import m, mailbox, t
from inbox_cleanout.classify import classify, domain_matches


def one(config, *messages, **kw):
    thread = mailbox(t("x", *messages, **kw)).list_threads()[0]
    return classify(thread, config)


def test_domain_matching_includes_subdomains_only():
    assert domain_matches("notify.cloudflare.com", "cloudflare.com")
    assert domain_matches("github.com", "github.com")
    assert not domain_matches("notgithub.com", "github.com")


def test_sender_and_content_are_both_needed_when_both_given(config):
    # A DMARC rule needs the dmarc sender AND a report subject.
    assert one(config, m("1", "dmarc@mail.example", "Report domain: example.org")).name == "DMARC reports"
    assert one(config, m("1", "dmarc@mail.example", "Lunch on Friday?")) is None


def test_first_matching_category_wins(config):
    # "Your order receipt" from an ad domain is a receipt, because receipts come first.
    cat = one(config, m("1", "hello@deals.shop.example", "Your order receipt"))
    assert cat.name == "Receipts & bills"


def test_shared_sender_never_caught_by_sender_only_rule(config):
    assert one(config, m("1", "orders@fooddelivery.example", "Rate your delivery")) is None
    other = one(config, m("1", "promos@fooddelivery.example", "Rate your delivery"))
    assert other.name == "Ads"  # a different address at the same domain is still an ad


def test_except_words_anywhere_in_thread_exclude(config):
    cat = one(
        config,
        m("1", "jobs@acme.example", "Thank you for applying", date="2026-11-01T10:00:00Z"),
        m("2", "jobs@acme.example", "Update", snippet="Unfortunately we went with other candidates"),
    )
    assert cat.name == "Job search"


def test_header_requirement(config):
    assert one(config, m("1", "a@kettle.example", "20% off")) is None
    cat = one(config, m("1", "a@kettle.example", "20% off", headers={"List-Unsubscribe": "<https://k.example/u>"}))
    assert cat.name == "Promotions"


def test_my_own_messages_are_not_classified(config):
    assert one(config, m("1", "you@example.com", "Thank you for applying", from_me=True)) is None
