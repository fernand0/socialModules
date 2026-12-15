import configparser
import time  # Import time for mocking getNextTime
from unittest.mock import MagicMock, patch

import pytest

import socialModules
from socialModules.moduleRules import ConfigError, moduleRules


@pytest.fixture
def mock_rules_args():
    """Provides a MagicMock args object for moduleRules tests."""
    mock_args = MagicMock()
    mock_args.verbose = False
    mock_args.timeSlots = 0
    mock_args.noWait = False
    mock_args.checkBlog = None
    mock_args.simmulate = False
    return mock_args


# Utility to create a temporary configuration file


def make_config_file(tmp_path, content):
    config_file = tmp_path / ".rssBlogs"
    config_file.write_text(content)
    return str(config_file)


def test_missing_url(tmp_path, mock_rules_args):
    # Missing 'url' key
    config_content = """
    [blog1]
    service = reddit
    reddit = user
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    with pytest.raises(ConfigError):
        rules.checkRules(configFile=config_file)


def test_missing_config_file(tmp_path, mock_rules_args):
    rules = moduleRules(args=mock_rules_args)
    missing_file = tmp_path / ".rssBlogs"

    with pytest.raises(ConfigError, match="Configuration file not found"):
        rules.checkRules(configFile=str(missing_file))


@pytest.mark.parametrize("strict", [True, False])
def test_check_rules_records_unexpected_section_errors(
    tmp_path, mock_rules_args, strict
):
    config_file = make_config_file(
        tmp_path,
        "[blog1]\nurl = http://example.com/one\nservice = rss\n"
        "[blog2]\nurl = http://example.com/two\nservice = rss\n",
    )
    rules = moduleRules(args=mock_rules_args)

    with patch(
        "socialModules.ruleConfig.RuleConfigParser.process_section",
        side_effect=RuntimeError("section failure"),
    ), patch.object(rules, "_finalize_rules"), patch.object(
        rules, "_set_available_and_rules"
    ):
        if strict:
            with pytest.raises(ConfigError, match="Unexpected error in section"):
                rules.checkRules(configFile=config_file, strict=strict)
        else:
            rules.checkRules(configFile=config_file, strict=strict)

    expected_errors = 1 if strict else 2
    assert len(rules.config_errors) == expected_errors


def test_get_services_excludes_tester():
    rules = moduleRules()
    rules.indent = ""
    assert "tester" not in rules.getServices()["regular"]


def test_get_services_real_package():
    services = moduleRules().getServices()

    assert services["special"] == ["cache", "direct"]
    assert services["other"] == ["content", "google", "matrix", "publicationCache", "rules", "sieve", "tester"]
    regular = services["regular"]
    assert regular == sorted(regular, key=lambda s: s.lower())

    for excluded in (
        "cache",
        "direct",
        "content",
        "google",
        "matrix",
        "publicationCache",
        "rules",
        "sieve",
        "tester",
        "_skeleton",
    ):
        assert excluded not in regular

    for expected in (
        "blsk",
        "filterManager",
        "flickr",
        "forum",
        "gcalendar",
        "gitter",
        "gmail",
        "html",
        "imap",
        "imdb",
        "imgur",
        "instapaper",
        "linkedin",
        "mastodon",
        "medium",
        "notes",
        "reddit",
        "rss",
        "slack",
        "smtp",
        "telegram",
        "tumblr",
        "twitter",
        "wordpress",
    ):
        assert expected in regular


def test_get_services_filters_non_services(tmp_path, monkeypatch):
    (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "moduleSourceOnly.py").write_text(
        "import missing_optional_sdk\n"
        "class moduleSourceOnly:\n"
        "    def setApiPosts(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "modulePublishOnly.py").write_text(
        "class modulePublishOnly:\n"
        "    def publishApiPost(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "moduleCache.py").write_text(
        "class moduleCache:\n"
        "    def setApiPosts(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "moduleMismatch.py").write_text(
        "class moduleOther:\n"
        "    def setPosts(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "moduleHelper.py").write_text(
        "class moduleHelper:\n"
        "    def setClient(self): pass\n"
        "    def publishApiImage(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "module_skeleton.py").write_text(
        "class moduleSkeleton:\n"
        "    def setApiPosts(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "moduleScript.py").write_text(
        "def setPosts(): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "module.py").write_text(
        "class module:\n    def setPosts(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "moduleIgnored.py~").write_text(
        "class moduleIgnored:\n    def setPosts(self): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "moduleDir.py").mkdir()

    monkeypatch.setattr(socialModules, "__file__", str(tmp_path / "__init__.py"))
    services = moduleRules().getServices()

    assert services["special"] == ["cache", "direct"]
    assert services["other"] == ["helper", "mismatch", "script"]
    assert services["regular"] == ["publishOnly", "sourceOnly"]


def test_valid_config(tmp_path, mock_rules_args):
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = reddit
    reddit = user
    posts = posts
    direct = telegram
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    rules.checkRules(configFile=config_file)
    # There should be a source named 'reddit' in available (service name)
    assert any("reddit" in v["name"] for v in rules.available.values())
    # There should be rules for reddit
    assert any("reddit" in str(src) for src in rules.rules)


def test_no_duplicates(tmp_path, mock_rules_args):
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = reddit
    reddit = user
    posts = posts
    direct = telegram
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    rules.checkRules(configFile=config_file)
    # There should be no duplicates in sources
    srcs = [d["src"] for v in rules.available.values() for d in v["data"]]
    assert len(srcs) == len(set(srcs))


def test_empty_url(tmp_path, mock_rules_args):
    config_content = """
    [blog1]
    url =
    service = reddit
    reddit = user
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    with pytest.raises(ConfigError):
        rules.checkRules(configFile=config_file)


def test_multiple_sections(tmp_path, mock_rules_args):
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = reddit
    reddit = user
    posts = posts
    direct = telegram

    [blog2]
    url = http://another.com/rss
    service = mastodon
    mastodon = user2
    posts = posts
    direct = slack
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    rules.checkRules(configFile=config_file)
    names = [v["name"] for v in rules.available.values()]
    assert "reddit" in names
    assert "mastodon" in names


def test_non_numeric_max(tmp_path, mock_rules_args):
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = reddit
    reddit = user
    max = notanumber
    posts = posts
    direct = telegram
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    rules.checkRules(configFile=config_file)
    more = [d["more"] for v in rules.available.values() for d in v["data"]]
    assert any("max" in m for m in more)


def test_duplicate_destinations(tmp_path, mock_rules_args):
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = reddit
    reddit = user
    posts = posts
    direct = telegram
    direct = telegram
    """
    config_file = make_config_file(tmp_path, config_content)
    rules = moduleRules(args=mock_rules_args)
    # We expect a configuration error due to duplicate keys
    with pytest.raises(ConfigError):
        rules.checkRules(configFile=config_file)


def test_interactive_publish_reports_failed_publication(monkeypatch, capsys):
    rules = moduleRules()
    api_src = MagicMock()
    api_src.src = ("rss", "set", "source", "posts")
    api_src.getPosts.return_value = []
    api_dst = MagicMock()
    api_dst.publishPost.return_value = "Fail! simulated publication failure"
    api_dst.updateLastLink.return_value = {"success": True}

    rules.selectServiceInteractive = MagicMock(return_value="rss")
    rules.selectRuleInteractive = MagicMock(return_value=api_src)
    rules.selectActionInteractive = MagicMock(
        return_value=("direct", "post", "telegram", "account")
    )
    rules.readConfigDst = MagicMock(return_value=api_dst)
    rules.more = {api_src.src: {}}
    answers = iter(("Title", "https://example.test/item", "Body"))
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    rules.interactive_publish_with_rule()

    output = capsys.readouterr().out
    assert "Total attempts: 1" in output
    assert "Successful publications: 0" in output
    assert "Failed publications: 1" in output
    assert "An error occurred during publication" not in output
    api_dst.updateLastLink.assert_not_called()


def test_select_action_interactive_rejects_empty_rule(capsys):
    rules = moduleRules()
    api_src = MagicMock()
    api_src.src = ("rss", "set", "source", "posts")
    rules.rules = {api_src.src: []}

    assert rules.selectActionInteractive(api_src) is None
    assert "no actions" in capsys.readouterr().out.lower()


def test_select_action_interactive_rejects_invalid_selection(monkeypatch, capsys):
    rules = moduleRules()
    api_src = MagicMock()
    api_src.src = ("rss", "set", "source", "posts")
    rules.rules = {api_src.src: [("direct", "post", "telegram", "account")]}
    monkeypatch.setattr("builtins.input", lambda _prompt: "9")

    assert rules.selectActionInteractive(api_src) is None
    assert "invalid selection" in capsys.readouterr().out.lower()


def test_select_rule_interactive_handles_no_rules(capsys):
    rules = moduleRules()
    rules.get_rules_for_services = MagicMock(return_value=[])

    assert rules.selectRuleInteractive(service="rss") is None
    assert "no rules available" in capsys.readouterr().out.lower()


def make_basic_rules(tmp_path, mock_rules_args):
    rules = moduleRules(args=mock_rules_args)
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = rss
    rss = src_nick
    posts = posts
    direct = telegram
    telegram = dst_account_1
    """
    config_file = make_config_file(tmp_path, config_content)
    rules.checkRules(configFile=config_file)
    rules.args = MagicMock(verbose=True)
    rules.args.checkBlog = ""
    rules.args.simmulate = False
    rules.args.noWait = True
    rules.args.timeSlots = 1
    return rules


# Mock API instance for consistent behavior across tests
mock_api_instance = MagicMock()
mock_api_instance.fileNameBase.return_value = "/tmp/mock_file"
mock_api_instance.getLastLink.return_value = "mock_last_link"
mock_api_instance.getNextTime.return_value = (
    time.time(),
    100.0,
)  # Mock current time and sleep time
mock_api_instance.getNick.return_value = "mock_nick"
mock_api_instance.getName.return_value = "mock_name"
mock_api_instance.getUrl.return_value = "http://mock.url"
mock_api_instance.getClient.return_value = MagicMock()  # Mock the client object
mock_api_instance.getTime.return_value = (
    60.0  # Mock getTime to return a float (e.g., 60 minutes)
)
mock_api_instance.getLastTimePublished.return_value = (
    time.time() - 3600
)  # Mock last published time (e.g., 1 hour ago)
mock_api_instance.setPostsType.return_value = None
mock_api_instance.setMoreValues.return_value = None
mock_api_instance.setUrl.return_value = None
mock_api_instance.getMax.return_value = 1


@patch("socialModules.configMod.getModule", return_value=mock_api_instance)
@patch("socialModules.configMod.getApi", return_value=mock_api_instance)
@patch("socialModules.moduleRules.moduleRules._execute_single_action")
@patch("socialModules.moduleRules.moduleRules.readConfigSrc")
@patch("socialModules.moduleRules.moduleRules.readConfigDst")
def test_executeRules_calls_executeAction(
    mock_read_config_dst,
    mock_read_config_src,
    mock_execute_single_action,
    mock_get_api,
    mock_get_module,
    tmp_path,
    mock_rules_args,
):
    mock_api_src_instance = MagicMock()
    mock_api_src_instance.getUrl.return_value = "http://mock.url"
    mock_api_src_instance.setPostsType.return_value = None
    mock_api_src_instance.setMoreValues.return_value = None
    mock_api_src_instance.indent = ""
    mock_api_src_instance.getPostLink.return_value = "mock_post_link"
    mock_api_src_instance.getPosts.return_value = []
    mock_api_src_instance.getPostAction.return_value = "delete"

    mock_api_dst_instance = MagicMock()
    mock_api_dst_instance.getClient.return_value = MagicMock()
    mock_api_dst_instance.getNextTime.return_value = (time.time(), 100.0)
    mock_api_dst_instance.getTime.return_value = 60.0
    mock_api_dst_instance.getLastTimePublished.return_value = time.time() - 3600
    mock_api_dst_instance.setNextTime.return_value = None
    mock_api_dst_instance.getMax.return_value = 1
    mock_api_dst_instance.publishPost.return_value = "OK. Published!"
    mock_api_dst_instance.updateLastLink.return_value = "OK"
    mock_api_dst_instance.fileNameBase.return_value = "/tmp/mock_file"

    mock_read_config_src.return_value = mock_api_src_instance
    mock_read_config_dst.return_value = mock_api_dst_instance

    rules = make_basic_rules(tmp_path, mock_rules_args)
    rules.executeRules(max_workers=2)
    assert mock_execute_single_action.call_count == 1


@patch("socialModules.configMod.getModule", return_value=mock_api_instance)
@patch("socialModules.configMod.getApi", return_value=mock_api_instance)
@patch("socialModules.moduleRules.moduleRules._execute_single_action")
@patch("socialModules.moduleRules.moduleRules.readConfigSrc")
@patch("socialModules.moduleRules.moduleRules.readConfigDst")
def test_executeRules_respects_hold(
    mock_read_config_dst,
    mock_read_config_src,
    mock_execute_single_action,
    mock_get_api,
    mock_get_module,
    tmp_path,
    mock_rules_args,
):
    mock_api_src_instance = MagicMock()
    mock_api_src_instance.getUrl.return_value = "http://mock.url"
    mock_api_src_instance.setPostsType.return_value = None
    mock_api_src_instance.setMoreValues.return_value = None
    mock_api_src_instance.indent = ""
    mock_api_src_instance.getPostLink.return_value = "mock_post_link"
    mock_api_src_instance.getPosts.return_value = []
    mock_api_src_instance.getPostAction.return_value = "delete"

    mock_api_dst_instance = MagicMock()
    mock_api_dst_instance.getClient.return_value = MagicMock()
    mock_api_dst_instance.getNextTime.return_value = (time.time(), 100.0)
    mock_api_dst_instance.getTime.return_value = 60.0
    mock_api_dst_instance.getLastTimePublished.return_value = time.time() - 3600
    mock_api_dst_instance.setNextTime.return_value = None
    mock_api_dst_instance.getMax.return_value = 1
    mock_api_dst_instance.publishPost.return_value = "OK. Published!"
    mock_api_dst_instance.updateLastLink.return_value = "OK"
    mock_api_dst_instance.fileNameBase.return_value = "/tmp/mock_file"

    mock_read_config_src.return_value = mock_api_src_instance
    mock_read_config_dst.return_value = mock_api_dst_instance

    rules = make_basic_rules(tmp_path, mock_rules_args)
    rules.more[("rss", "set", "src_nick", "posts")] = {"hold": "yes"}
    rules.executeRules()
    assert mock_execute_single_action.call_count == 1


@patch("socialModules.configMod.getModule", return_value=mock_api_instance)
@patch("socialModules.configMod.getApi", return_value=mock_api_instance)
def test_executeRules_handles_exceptions(
    mock_get_api, mock_get_module, tmp_path, mock_rules_args
):
    rules = make_basic_rules(tmp_path, mock_rules_args)

    def fake_single_action(scheduled_action):
        if scheduled_action["rule_action"] == "action2":
            raise Exception("fail")
        return "ok"

    with patch(
        "socialModules.moduleRules.moduleRules._execute_single_action",
        side_effect=fake_single_action,
    ):
        rules.executeRules()


@patch("socialModules.configMod.getModule", return_value=mock_api_instance)
@patch("socialModules.configMod.getApi", return_value=mock_api_instance)
def test_executeRules_with_checkBlog(
    mock_get_api, mock_get_module, tmp_path, mock_rules_args
):
    rules = moduleRules(args=mock_rules_args)
    config_content = """
    [blog1]
    url = http://example.com/rss
    service = rss
    rss = src_nick
    posts = posts
    direct = telegram
    telegram = dst_account_1

    [blog2]
    url = http://another.com/rss
    service = mastodon
    mastodon = user2
    posts = posts
    direct = slack
    """
    config_file = make_config_file(tmp_path, config_content)
    rules.checkRules(configFile=config_file)
    rules.args = mock_rules_args
    rules.args.checkBlog = "rss0"  # Filter for rss0 (corresponding to blog1)
    rules.args.simmulate = False
    rules.args.noWait = True
    rules.args.timeSlots = 1

    called = []

    def fake_single_action(scheduled_action):
        called.append(scheduled_action)
        return "ok"

    with patch(
        "socialModules.moduleRules.moduleRules._execute_single_action",
        side_effect=fake_single_action,
    ):
        rules.executeRules()

    # Only actions from blog1 should be called
    assert len(called) == 1
    assert all(action["rule_metadata"]["section_name"] == "blog1" for action in called)


@pytest.mark.parametrize("max_workers", [0, -1])
def test_executeRules_rejects_non_positive_max_workers(
    mock_rules_args, max_workers
):
    rules = moduleRules(args=mock_rules_args)
    rules._prepare_actions = MagicMock(return_value=([], [], []))

    with pytest.raises(ValueError, match="max_workers must be a positive integer"):
        rules.executeRules(max_workers=max_workers)


def test_executeRules_rejects_invalid_worker_environment(
    mock_rules_args, monkeypatch
):
    rules = moduleRules(args=mock_rules_args)
    rules._prepare_actions = MagicMock(return_value=([], [], []))
    monkeypatch.setenv("SOCIALMODULES_MAX_WORKERS", "many")

    with pytest.raises(
        ValueError, match="SOCIALMODULES_MAX_WORKERS must be a positive integer"
    ):
        rules.executeRules()


@patch("socialModules.moduleRules.getApi", return_value=None)
def test_readConfigSrc_fail(mock_get_api, mock_rules_args):
    rules = moduleRules(args=mock_rules_args)
    src = ("rss", "set", "some_nick", "posts")
    more = {}
    apiSrc = rules.readConfigSrc("", src, more)
    assert apiSrc is None


@patch("socialModules.moduleRules.getApi", return_value=None)
def test_readConfigDst_fail(mock_get_api, mock_rules_args):
    rules = moduleRules(args=mock_rules_args)
    action = ("direct", "post", "some_service", "some_account")
    more = {}
    apiSrc = MagicMock()
    apiDst = rules.readConfigDst("", action, more, apiSrc)
    assert apiDst is None


def test_process_sources_handles_unavailable_module(mock_rules_args):
    rules = moduleRules(args=mock_rules_args)
    rules.indent = ""
    config = configparser.ConfigParser()
    config.read_string(
        "[blog1]\n"
        "url = http://example.com/rss\n"
        "service = rss\n"
        "rss = source\n"
    )

    with patch("socialModules.moduleRules.getModule", return_value=None):
        source, service, api = rules._process_sources(
            "blog1",
            config,
            {"regular": ["rss"], "special": ["cache", "direct"]},
            "http://example.com/rss",
            {},
            set(),
            set(),
            [],
        )

    assert source is None
    assert service == "rss"
    assert api is None


def make_basic_scheduled_action():
    # Helper to create a basic scheduled_action dictionary for testing
    return {
        "rule_key": ("rss", "set", "src_nick", "posts"),
        "rule_metadata": {},
        "rule_action": ("direct", "post", "telegram", "dst_account_1"),
        "rule_index": 0,
        "action_index": 0,
        "args": MagicMock(simmulate=False, timeSlots=1, noWait=True),
        "simmulate": False,
        "name_action": "[rss0]",
        "nameA": "----------[rss0]> Action 0:",
        "timeSlots": 1,
        "noWait": True,
    }


@patch("socialModules.moduleRules.moduleRules.readConfigSrc", return_value=None)
def test_execute_single_action_readConfigSrc_fail(
    mock_read_config_src, tmp_path, mock_rules_args
):
    rules = moduleRules(args=mock_rules_args)
    # Mock rules.args and rules.more as they are expected by _execute_single_action
    mock_rules_args.simmulate = False
    mock_rules_args.timeSlots = 1
    mock_rules_args.noWait = True
    rules.more = {}

    scheduled_action = make_basic_scheduled_action()
    result = rules._execute_single_action(scheduled_action)

    assert result["success"] is False
    assert "error" in result
    assert "Source Error. No client for" in result["error"] or "No execution" in result["error"]


@patch("socialModules.moduleRules.moduleRules.readConfigSrc", return_value=MagicMock())
@patch(
    "socialModules.moduleRules.moduleRules.readConfigDst",
    return_value=MagicMock(getClient=MagicMock(return_value=None)),
)
def test_execute_single_action_readConfigDst_fail(
    mock_read_config_dst, mock_read_config_src, tmp_path, mock_rules_args
):
    rules = moduleRules(args=mock_rules_args)
    # Mock rules.args and rules.more as they are expected by _execute_single_action
    mock_rules_args.simmulate = False
    mock_rules_args.timeSlots = 1
    mock_rules_args.noWait = True
    rules.more = {}

    scheduled_action = make_basic_scheduled_action()
    result = rules._execute_single_action(scheduled_action)

    assert result["success"] is False
    assert "error" in result
    assert "client for" in result["error"] or "No execution" in result["error"]


@patch("socialModules.moduleRules.moduleRules.readConfigSrc", return_value=MagicMock())
@patch("socialModules.moduleRules.moduleRules.readConfigDst", return_value=None)
def test_execute_single_action_handles_missing_destination(
    mock_read_config_dst, mock_read_config_src, tmp_path, mock_rules_args
):
    rules = moduleRules(args=mock_rules_args)
    mock_rules_args.simmulate = False
    mock_rules_args.timeSlots = 1
    mock_rules_args.noWait = True
    rules.more = {}

    result = rules._execute_single_action(make_basic_scheduled_action())

    assert result["success"] is False
    assert "Destination Error. No client for" in result["error"]


def test_has_set_and_publish_methods_when_module_unavailable():
    rules = moduleRules()
    with patch("socialModules.moduleRules.getModule", return_value=None):
        assert rules.hasSetMethods("missing") == []
        assert rules.hasPublishMethod("missing") == []


def test_has_set_methods_inspects_own_and_api_methods():
    class BaseContent:
        def setPosts(self):
            pass

    BaseContent.setPosts.__module__ = "socialModules.moduleContent"

    class FakeFilterManager(BaseContent):
        def setDrafts(self):
            pass

        def setApiFavs(self):
            pass

        def setClient(self):
            pass

    FakeFilterManager.setDrafts.__module__ = "socialModules.moduleFilterManager"
    FakeFilterManager.setApiFavs.__module__ = "socialModules.moduleFilterManager"
    FakeFilterManager.setClient.__module__ = "socialModules.moduleFilterManager"

    rules = moduleRules()
    with patch(
        "socialModules.moduleRules.getModule", return_value=FakeFilterManager()
    ) as mock_get:
        methods = rules.hasSetMethods("filterManager")
        assert set(methods) == {("set", "drafts"), ("set", "favs")}
        # Second call uses per-instance cache instead of calling getModule again.
        assert set(rules.hasSetMethods("filterManager")) == {
            ("set", "drafts"),
            ("set", "favs"),
        }
        assert mock_get.call_count == 1

    # Inherited setPosts from Content must not count when not overridden.
    class InheritedOnly(BaseContent):
        pass

    other_rules = moduleRules()
    with patch(
        "socialModules.moduleRules.getModule", return_value=InheritedOnly()
    ):
        assert other_rules.hasSetMethods("smtp") == []


def test_has_publish_method_filters_image_and_caches_per_instance():
    class FakeService:
        def publishApiPost(self):
            pass

        def publishApiImage(self):
            pass

        def publishApiRT(self):
            pass

        def publishPost(self):
            pass

    rules = moduleRules()
    with patch(
        "socialModules.moduleRules.getModule", return_value=FakeService()
    ) as mock_get:
        methods = rules.hasPublishMethod("twitter")
        assert set(methods) == {("publish", "post"), ("publish", "rt")}
        assert set(rules.hasPublishMethod("twitter")) == {
            ("publish", "post"),
            ("publish", "rt"),
        }
        assert mock_get.call_count == 1


@pytest.mark.parametrize(
    ("publication_result", "expected"),
    [
        (None, False),
        ("", False),
        ("Fail! publication failed", False),
        ("failed! publication failed", False),
        ("ERROR: publication failed", False),
        ("OK. Published!", True),
        ("Published successfully", True),
        ({"success": True}, True),
        ({"success": False}, False),
        ({"error": "publication failed"}, False),
        ({"result": "published"}, True),
    ],
)
def test_is_publication_successful_normalizes_results(
    publication_result, expected
):
    rules = moduleRules()

    assert rules._is_publication_successful(publication_result) is expected


def test_execute_post_action_skips_failed_publication():
    rules = moduleRules()
    rules.args = MagicMock(verbose=False)
    api_src = MagicMock()
    api_src.get_empty_res_dict.return_value = {}
    api_src.getPostAction.return_value = "delete"
    api_dst = MagicMock()

    result = rules.executePostAction(
        "",
        "",
        api_src,
        api_dst,
        False,
        True,
        -1,
        "Fail! publication failed",
    )

    assert result["action"] == "delete"
    api_src.deleteNextPost.assert_not_called()


@patch("socialModules.moduleRules.os.path.exists", return_value=True)
@patch("socialModules.moduleRules.os.path.getmtime", return_value=123.0)
@patch("socialModules.moduleRules.os.path.getctime")
def test_publication_check_uses_modification_time(
    mock_getctime, mock_getmtime, mock_exists
):
    rules = moduleRules()
    rules._get_filename_base = MagicMock(return_value="publication")

    result = rules._get_publication_check_data(
        ("rss", "set", "source", "posts"),
        ("direct", "post", "telegram", "destination"),
        {"max": "2", "time": "1.5"},
    )

    assert result == (2, 1.5, 123.0)
    mock_getmtime.assert_called_once()
    mock_getctime.assert_not_called()


def test_check_rules_preserves_services_and_supports_cache_source(
    tmp_path, mock_rules_args
):
    config_file = make_config_file(
        tmp_path,
        "[blog1]\n"
        "url = http://example.com\n"
        "service = cache\n"
        "posts = posts\n"
        "direct = rss\n"
        "rss = dst_user\n",
    )
    rules = moduleRules(args=mock_rules_args)
    services = {
        "special": ["cache", "direct"],
        "regular": ["rss"],
        "other": ["service"],
    }
    mock_cache_api = MagicMock()
    with patch.object(rules, "getServices", return_value=services):
        with patch("socialModules.moduleRules.getModule", return_value=mock_cache_api):
            with patch.object(
                rules, "hasSetMethods", return_value=[("set", "posts")]
            ):
                with patch.object(
                    rules, "hasPublishMethod", return_value=[("publish", "post")]
                ):
                    rules.checkRules(configFile=config_file)

    assert services["regular"] == ["rss"]
    assert any(src[0] == "cache" for src in rules.rules)
