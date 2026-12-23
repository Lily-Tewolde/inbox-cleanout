import yaml
from conftest import AGENT, m, mailbox, t
from inbox_cleanout.classify import classify
from inbox_cleanout.config import parse_config
from inbox_cleanout.discover import discover, org_domain


def test_org_domain():
    assert org_domain("mail.rec-league.example") == "rec-league.example"
    assert org_domain("news.shop.co.uk") == "shop.co.uk"
    assert org_domain("example.com") == "example.com"


def league(n):
    return [t(f"r{i}", m(f"m{i}", "scores@rec-league.example", f"Game {i} results")) for i in range(n)]


def test_small_groups_are_not_proposed(config):
    assert discover(mailbox(*league(2)).list_threads(), config) == []


def test_protected_and_categorised_threads_are_not_counted(config):
    threads = league(2) + [t("s", m("x", "scores@rec-league.example", "Game x"), starred=True)]
    threads += [t("g", m("y", "notifications@github.com", "CI"))]
    assert discover(mailbox(*threads).list_threads(), config) == []


def test_accepting_a_proposal_sorts_those_threads(config):
    box = mailbox(*league(4))
    [proposal] = discover(box.list_threads(), config)
    assert proposal.kind == "new" and proposal.category == "Rec League" and proposal.suggested_action == "label"
    data = yaml.safe_load((AGENT / "config.example.yaml").read_text())
    data["categories"] += yaml.safe_load(proposal.to_yaml())
    accepted = parse_config(data)
    assert all(classify(th, accepted).name == "Rec League" for th in box.list_threads())
    assert discover(box.list_threads(), accepted) == []


def test_list_senders_get_skip_inbox_suggestion(config):
    h = {"List-Unsubscribe": "<https://garden.example/u>"}
    box = mailbox(*[t(f"g{i}", m(f"m{i}", "tips@garden.example", f"Tip {i}", headers=h)) for i in range(3)])
    [p] = discover(box.list_threads(), config)
    assert p.suggested_action == "skip_inbox"
