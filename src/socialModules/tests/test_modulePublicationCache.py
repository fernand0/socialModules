import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from socialModules.modulePublicationCache import PublicationCache


def create_cache(tmp_path, publications):
    cache_file = tmp_path / "publication_cache.json"
    cache_file.write_text(json.dumps(publications), encoding="utf-8")
    return PublicationCache(str(cache_file))


def test_get_publication_status_groups_related_services(tmp_path):
    cache = create_cache(
        tmp_path,
        {
            "slack_1": {
                "id": "slack_1",
                "title": "Article",
                "original_link": "https://example.com/article",
                "service": "slack",
            },
            "smtp_1": {
                "id": "smtp_1",
                "title": "Article",
                "original_link": "https://example.com/article",
                "service": "smtp",
                "response_link": None,
            },
            "linkedin_1": {
                "id": "linkedin_1",
                "title": "Article",
                "original_link": "https://example.com/article",
                "service": "linkedin",
                "response_link": "https://linkedin.example/post/1",
            },
        },
    )

    status = cache.get_publication_status("slack_1")

    assert status["published"] is True
    assert status["services"] == {
        "smtp": True,
        "instapaper": False,
        "tumblr": False,
        "linkedin": True,
        "mastodon": False,
        "blsk": False,
    }
    assert status["missing_services"] == ["instapaper", "tumblr", "mastodon", "blsk"]
    assert {publication["id"] for publication in status["publications"]} == {
        "smtp_1",
        "linkedin_1",
    }


def test_get_publication_status_distinguishes_no_publication(tmp_path):
    cache = create_cache(
        tmp_path,
        {
            "slack_1": {
                "id": "slack_1",
                "title": "Article",
                "original_link": "https://example.com/article",
                "service": "slack",
            }
        },
    )

    status = cache.get_publication_status("slack_1", services=["smtp", "blsk"])

    assert status["published"] is False
    assert status["services"] == {"smtp": False, "blsk": False}
    assert status["missing_services"] == ["smtp", "blsk"]


def test_get_publication_status_returns_none_for_unknown_source(tmp_path):
    cache = create_cache(tmp_path, {})

    assert cache.get_publication_status("slack_missing") is None


def test_get_publication_status_against_longer_cache(tmp_path):
    cache = create_cache(
        tmp_path,
        {
            "slack_1": {
                "id": "slack_1",
                "title": "First article",
                "original_link": "https://example.com/first",
                "service": "slack",
            },
            "smtp_1": {
                "id": "smtp_1",
                "title": "First article",
                "original_link": "https://example.com/first",
                "service": "smtp",
            },
            "mastodon_1": {
                "id": "mastodon_1",
                "title": "First article",
                "original_link": "https://example.com/first",
                "service": "mastodon",
            },
            "slack_2": {
                "id": "slack_2",
                "title": "Second article",
                "original_link": "https://example.com/second",
                "service": "slack",
            },
            "linkedin_2": {
                "id": "linkedin_2",
                "title": "Second article",
                "original_link": "https://example.com/second",
                "service": "linkedin",
            },
            "blsk_2": {
                "id": "blsk_2",
                "title": "Second article",
                "original_link": "https://example.com/second",
                "service": "slack",
            },
            "slack_unrelated": {
                "id": "slack_unrelated",
                "title": "Unrelated article",
                "original_link": "https://example.com/unrelated",
                "service": "slack",
            },
        },
    )

    first_status = cache.get_publication_status("slack_1")
    second_status = cache.get_publication_status("slack_2")

    assert first_status["services"]["smtp"] is True
    assert first_status["services"]["mastodon"] is True
    assert first_status["services"]["linkedin"] is False
    assert second_status["services"]["linkedin"] is True
    assert second_status["services"]["blsk"] is True
    assert second_status["services"]["smtp"] is False
    assert first_status["original_link"] != second_status["original_link"]


def test_get_publication_statuses_checks_all_source_entries(tmp_path):
    cache = create_cache(
        tmp_path,
        {
            "slack_1": {
                "id": "slack_1",
                "original_link": "https://example.com/first",
                "service": "slack",
            },
            "linkedin_1": {
                "id": "linkedin_1",
                "original_link": "https://example.com/first",
                "service": "linkedin",
            },
            "slack_2": {
                "id": "slack_2",
                "original_link": "https://example.com/second",
                "service": "slack",
            },
            "smtp_2": {
                "id": "smtp_2",
                "original_link": "https://example.com/second",
                "service": "smtp",
            },
        },
    )

    statuses = cache.get_publication_statuses()
    statuses_by_id = {status["source_id"]: status for status in statuses}

    assert set(statuses_by_id) == {"slack_1", "slack_2"}
    assert statuses_by_id["slack_2"]["services"]["smtp"] is True
    assert statuses_by_id["slack_1"]["services"]["linkedin"] is True


def test_get_daily_publication_statuses_groups_links_and_classifies_services(
    tmp_path,
):
    cache = create_cache(
        tmp_path,
        {
            "slack_1": {
                "id": "slack_1",
                "original_link": "https://example.com/article",
                "service": "slack",
                "publication_date": "2026-12-10T08:00:00",
            },
            "slack_1_duplicate": {
                "id": "slack_1_duplicate",
                "original_link": "https://example.com/article",
                "service": "slack",
                "publication_date": "2026-12-10T09:00:00",
            },
            "smtp_old": {
                "id": "smtp_old",
                "original_link": "https://example.com/article",
                "service": "smtp",
                "publication_date": "2026-12-09T08:00:00",
            },
            "linkedin_today": {
                "id": "linkedin_today",
                "original_link": "https://example.com/article",
                "service": "linkedin",
                "publication_date": "2026-12-10T10:00:00",
            },
            "slack_2": {
                "id": "slack_2",
                "original_link": "https://example.com/other",
                "service": "slack",
                "publication_date": "2026-12-09T08:00:00",
            },
        },
    )

    statuses = cache.get_daily_publication_statuses(
        "2026-12-10", services=["smtp", "linkedin", "mastodon"]
    )

    assert len(statuses) == 1
    status = statuses[0]
    assert status["source_id"] == "slack_1"
    assert status["published_today"] == ["linkedin"]
    assert status["published_previously"] == ["smtp"]
    assert status["missing_services"] == ["mastodon"]
    assert status["services"]["linkedin"] == {"today": True, "previously": False}
    assert status["services"]["smtp"] == {"today": False, "previously": True}


def test_get_daily_publication_statuses_defaults_to_today(tmp_path, monkeypatch):
    class FrozenDateTime:
        @classmethod
        def now(cls):
            return datetime(2026, 12, 10, 23, 0)

    from socialModules import modulePublicationCache

    monkeypatch.setattr(modulePublicationCache, "datetime", FrozenDateTime)
    cache = create_cache(
        tmp_path,
        {
            "slack_1": {
                "id": "slack_1",
                "original_link": "https://example.com/article",
                "service": "slack",
                "publication_date": "2026-12-10T08:00:00",
            }
        },
    )

    assert cache.get_daily_publication_statuses(services=["smtp"]) == [
        {
            "source_id": "slack_1",
            "original_link": "https://example.com/article",
            "publication_date": "2026-12-10",
            "services": {"smtp": {"today": False, "previously": False}},
            "published_today": [],
            "published_previously": [],
            "missing_services": ["smtp"],
        }
    ]


def test_get_daily_publication_statuses_is_not_limited_to_slack(tmp_path):
    cache = create_cache(
        tmp_path,
        {
            "linkedin_1": {
                "id": "linkedin_1",
                "original_link": "https://example.com/article",
                "service": "linkedin",
                "publication_date": "2026-12-10T10:00:00",
            },
            "smtp_1": {
                "id": "smtp_1",
                "original_link": "https://example.com/article",
                "service": "smtp",
                "publication_date": "2026-12-09T10:00:00",
            },
        },
    )

    statuses = cache.get_daily_publication_statuses("2026-12-10")

    assert [status["original_link"] for status in statuses] == [
        "https://example.com/article"
    ]
    assert statuses[0]["published_today"] == ["linkedin"]
    assert statuses[0]["published_previously"] == ["smtp"]


def test_get_daily_publication_statuses_orders_partial_complete_and_single(
    tmp_path,
):
    publications = {}
    services = ["smtp", "linkedin", "mastodon"]
    for service in services:
        publications[f"{service}_complete"] = {
            "id": f"{service}_complete",
            "original_link": "https://example.com/complete",
            "service": service,
            "publication_date": "2026-12-10T10:00:00",
        }
    publications.update(
        {
            "smtp_partial": {
                "id": "smtp_partial",
                "original_link": "https://example.com/partial",
                "service": "smtp",
                "publication_date": "2026-12-10T10:00:00",
            },
            "linkedin_partial": {
                "id": "linkedin_partial",
                "original_link": "https://example.com/partial",
                "service": "linkedin",
                "publication_date": "2026-12-10T10:00:00",
            },
            "smtp_single": {
                "id": "smtp_single",
                "original_link": "https://example.com/single",
                "service": "smtp",
                "publication_date": "2026-12-10T10:00:00",
            },
        }
    )
    cache = create_cache(tmp_path, publications)

    statuses = cache.get_daily_publication_statuses(
        "2026-12-10", services=services
    )

    assert {
        status["original_link"] for status in statuses
    } == {
        "https://example.com/partial",
        "https://example.com/complete",
        "https://example.com/single",
    }


def test_add_publication_writes_compact_schema_with_users_and_dates(tmp_path):
    cache_file = tmp_path / "publication_cache.json"
    cache = PublicationCache(str(cache_file))

    id1 = cache.add_publication(
        title="Freenet 1.0",
        original_link="https://freenet.org/about/news/freenet-1-0/",
        service="mastodon",
        source_service="cache",
        user="@fernand0@mastodon.social",
        publication_date="2026-12-29T18:15:04",
    )
    id2 = cache.add_publication(
        title="Freenet 1.0",
        original_link="https://freenet.org/about/news/freenet-1-0/",
        service="mastodon",
        source_service="cache",
        user="@fernand0@mastodon.social",
        response_link="https://mastodon.social/@fernand0/117870723269699621",
        publication_date="2026-12-30T10:00:00",
    )
    cache.add_publication(
        title="Freenet 1.0",
        original_link="https://freenet.org/about/news/freenet-1-0/",
        service="mastodon",
        source_service="cache",
        user="@other@mastodon.social",
        publication_date="2026-12-30T11:00:00",
    )

    assert id1 is not None
    assert id2 is not None
    assert id1 != id2

    raw = json.loads(cache_file.read_text(encoding="utf-8"))
    assert raw == {
        "https://freenet.org/about/news/freenet-1-0/": {
            "title": "Freenet 1.0",
            "source_service": "cache",
            "services": {
                "mastodon": {
                    "@fernand0@mastodon.social": [
                        "2026-12-29T18:15:04",
                        [
                            "2026-12-30T10:00:00",
                            "https://mastodon.social/@fernand0/117870723269699621",
                        ],
                    ],
                    "@other@mastodon.social": ["2026-12-30T11:00:00"],
                }
            },
        }
    }

    status = cache.get_publication_status(
        "https://freenet.org/about/news/freenet-1-0/",
        services=["mastodon", "linkedin"],
    )
    assert status["published"] is True
    assert status["services"] == {"mastodon": True, "linkedin": False}
    assert len(status["publications"]) == 3


def test_compact_cache_update_delete_stats_and_reload(tmp_path):
    cache_file = tmp_path / "publication_cache.json"
    cache = PublicationCache(str(cache_file))

    pub_id = cache.add_publication(
        title="Article",
        original_link="https://example.com/article",
        service="mastodon",
        user="@fernand0@mastodon.social",
        publication_date="2026-12-29T18:15:04",
    )
    assert cache.update_response_link(
        pub_id, "https://mastodon.social/@fernand0/12345"
    )

    reloaded = PublicationCache(str(cache_file))
    pubs = reloaded.get_publications_by_original_link("https://example.com/article")
    assert len(pubs) == 1
    assert pubs[0]["response_link"] == "https://mastodon.social/@fernand0/12345"
    assert pubs[0]["user"] == "@fernand0@mastodon.social"
    assert reloaded.get_stats() == {
        "mastodon": {
            "total": 1,
            "with_response_link": 1,
            "without_response_link": 0,
        }
    }

    assert cache.delete_publication(pub_id) is True
    assert json.loads(cache_file.read_text(encoding="utf-8")) == {}


def test_extract_response_link_from_res_dict():
    from socialModules.moduleContent import Content

    content = Content()
    res_with_post_url = {
        "success": True,
        "post_url": "https://mastodon.social/@fernand0/117870723269699621",
        "error_message": "",
        "raw_response": {"url": "https://mastodon.social/@fernand0/117870723269699621"},
    }
    assert (
        content._extract_response_link_from_reply(res_with_post_url, "mastodon")
        == "https://mastodon.social/@fernand0/117870723269699621"
    )

    res_with_raw_only = {
        "success": True,
        "post_url": "",
        "error_message": "",
        "raw_response": {"url": "https://mastodon.social/@fernand0/999"},
    }
    assert (
        content._extract_response_link_from_reply(res_with_raw_only, "mastodon")
        == "https://mastodon.social/@fernand0/999"
    )


def test_module_cache_get_cache_user_distinguishes_destinations():
    from socialModules.moduleCache import moduleCache

    class DummyDst:
        def __init__(self, service, user):
            self._service = service
            self._user = user

        def getService(self):
            return self._service

        def getUser(self):
            return self._user

        def getNick(self):
            return ""

    cache_mod = moduleCache()
    cache_mod.user = "http://fernand0-errbot.slack.com/"
    cache_mod.apiDst = DummyDst("Mastodon", "@fernand0@mastodon.social")

    assert cache_mod.getCacheUser() == "mastodon:@fernand0@mastodon.social"
