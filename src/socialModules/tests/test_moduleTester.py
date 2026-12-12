import importlib
from unittest.mock import MagicMock, patch

from socialModules.moduleTester import ModuleTester

module_rules_module = importlib.import_module("socialModules.moduleRules")


class FakeRules:
    def __init__(self, selected_rules):
        self.selected_rules = selected_rules
        self.rules = {}
        self.more = {}

    def checkRules(self):
        return None

    def selectRule(self, _name):
        return self.selected_rules


def test_setup_returns_false_when_no_rules_are_available(capsys):
    module = MagicMock()
    module.getService.return_value = "rss"

    with patch.object(module_rules_module, "moduleRules", return_value=FakeRules([])):
        tester = ModuleTester(module)
        assert tester.setup() is False
    assert "No rules available for rss." in capsys.readouterr().out


def test_setup_rejects_out_of_range_rule_selection(monkeypatch, capsys):
    module = MagicMock()
    module.getService.return_value = "rss"
    source_rule = ("rss", "set", "source", "posts")
    fake_rules = FakeRules([source_rule])
    fake_rules.rules[source_rule] = [("direct", "post", "telegram", "account")]
    monkeypatch.setattr("builtins.input", lambda _prompt: "9")

    with patch.object(module_rules_module, "moduleRules", return_value=fake_rules):
        tester = ModuleTester(module)
        assert tester.setup() is False
    assert "Invalid selection" in capsys.readouterr().out
