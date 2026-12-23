import pytest
import yaml
from conftest import AGENT
from inbox_cleanout.config import ConfigError, parse_config


def base():
    return yaml.safe_load((AGENT / "config.example.yaml").read_text())


def test_example_config_loads(config):
    names = [c.name for c in config.categories]
    for wanted in [
        "Job search",
        "Clients",
        "Receipts & bills",
        "Accounts & security",
        "Dev notifications",
        "Newsletters",
        "Promotions",
        "Travel",
        "Personal",
        "Applications Sent",
        "DMARC reports",
    ]:
        assert wanted in names
    assert config.archive.older_than_days == 90
    assert config.protect.sent_by_me is True


@pytest.mark.parametrize("action", ["delete", "permanent_delete", "send", "forward"])
def test_no_destructive_or_sending_actions(action):
    data = base()
    data["categories"][0]["action"] = action
    with pytest.raises(ConfigError, match="no delete"):
        parse_config(data)


def test_sent_by_me_protection_cannot_be_turned_off():
    data = base()
    data["protect"]["sent_by_me"] = False
    with pytest.raises(ConfigError, match="can't be turned off"):
        parse_config(data)


def test_empty_match_is_refused():
    data = base()
    data["categories"].append({"name": "Everything", "action": "trash", "match": {}})
    with pytest.raises(ConfigError, match="match everything"):
        parse_config(data)


def test_unknown_keys_are_refused():
    data = base()
    data["categories"][0]["match"]["from_domian"] = ["typo.example"]
    with pytest.raises(ConfigError, match="unknown key"):
        parse_config(data)


def test_me_is_required():
    data = base()
    data["me"] = []
    with pytest.raises(ConfigError, match="'me'"):
        parse_config(data)


def test_archive_age_must_exceed_recent_window():
    data = base()
    data["archive"]["older_than_days"] = 3
    with pytest.raises(ConfigError):
        parse_config(data)


def test_duplicate_category_names_refused():
    data = base()
    data["categories"].append(dict(data["categories"][0]))
    with pytest.raises(ConfigError, match="twice"):
        parse_config(data)
