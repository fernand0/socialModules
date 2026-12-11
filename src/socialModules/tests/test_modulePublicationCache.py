import json
import os
import sys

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
        "tumblr": False,
        "linkedin": True,
        "mastodon": False,
        "blsk": False,
    }
    assert status["missing_services"] == ["tumblr", "mastodon", "blsk"]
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
