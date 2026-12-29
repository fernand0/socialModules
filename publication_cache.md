# Publication Cache Redesign Notes

Notes from reviewing `src/socialModules/modulePublicationCache.py`, `publication_cache.json`, `src/socialModules/moduleContent.py`, and `src/socialModules/moduleMastodon.py`.

## 1. Issues with the Current Design

- **Duplicated metadata**: `publication_cache.json` stores one top-level entry per `(link, service)` event keyed by `f"{service}_{int(timestamp)}"`. Shared fields (`title`, `original_link`, `source_service`) and `id` (both key and `"id"` field) are repeated for every service.
- **Expensive lookups**: `get_publication_status()` scans all entries to match `original_link`, and `get_publication_statuses()` calls it in a loop ($O(N^2)$).
- **ID collisions**: `add_publication()` uses 1-second timestamp resolution (`int(datetime.now().timestamp())`), so two publications to the same service within the same second overwrite each other.
- **Inconsistent service resolution**: Status methods extract the service prefix from `id.split("_", 1)[0]` before falling back to `pub["service"]`, whereas `get_publications_by_service()` and `get_stats()` read `pub["service"]` directly.
- **Read/write state mismatch**: Mutating methods reload from disk under `self.lock`, while read methods inspect `self.publications` in memory without reloading.
- **Monolithic class**: `PublicationCache` mixes storage/locking, status queries, interactive CLI menus, backup/restore, and CSV/JSON/summary exports.

## 2. Proposed Compact Schema (Link-Keyed JSON)

Key the top-level dictionary by `original_link`, group by `service` and `user`, drop `id` and the `"date"` key, and omit `null` fields (`response_link`, `source_service` when `None`).

Under `services[service][user]`, store a list of entries:
- A **date string** `"YYYY-MM-DDTHH:MM:SS.ffffff"` when there is no `response_link`.
- A **2-element list** `["YYYY-MM-DDTHH:MM:SS.ffffff", "<response_link>"]` when a `response_link` is present.
- If `user` is `None`, fall back to `""` or `"default"`.

### Example

```json
{
  "https://simonwillison.net/2026/Dec/13/shot-scraper-video/": {
    "title": "shot-scraper video, to help agents make videos of their work (Datasette Advent Day 13)",
    "services": {
      "slack": {
        "http://fernand0-errbot.slack.com/": ["2026-12-29T18:08:05.933763"]
      },
      "instapaper": {
        "fernand0kobo": [
          ["2026-12-29T18:08:08.495321", "https://getinstapaper.com/read/"]
        ]
      },
      "smtp": {
        "ftricas@elmundoesimperfecto.com": ["2026-12-29T18:08:11.353544"]
      }
    }
  },
  "https://asavecesunafoto.wordpress.com/2026/12/29/invasiones/": {
    "title": "Invasión(es)",
    "source_service": "rss",
    "services": {
      "mastodon": {
        "@fernand0@mastodon.social": ["2026-12-29T18:11:33.736798"]
      },
      "blsk": {
        "fernand0.bsky.social": ["2026-12-29T18:25:32.971008"]
      }
    }
  },
  "https://freenet.org/about/news/freenet-1-0/": {
    "title": "Freenet 1.0",
    "source_service": "cache",
    "services": {
      "mastodon": {
        "@fernand0@mastodon.social": ["2026-12-29T18:15:04.353939"]
      },
      "tumblr": {
        "fernand0": ["2026-12-29T18:40:52.379479"]
      },
      "linkedin": {
        "Fernando Tricas": ["2026-12-29T18:41:07.949364"]
      }
    }
  }
}
```

### Benefits
- Stores `title`, `original_link`, and `source_service` once per link.
- Preserves multi-user and multi-date history per `(link, service, user)`.
- Makes link and service status lookups $O(1)$ (`cache[original_link]["services"]`).
- Eliminates ID collisions.

## 3. Compatibility & Migration

- **Auto-migration on load**: `_load_cache_unlocked()` can detect legacy flat entries (top-level values containing `"original_link"` instead of `"services"`) and convert them into the link-keyed format.
- **API updates**:
  - `get_publication_status()` can accept `original_link` directly (replacing `source_id`, which was only used to look up `original_link`).
  - `add_publication()` can return `True` / `original_link` (callers in `moduleContent.py` only check truthiness).
  - Existing query/export methods (`get_publications_by_service`, `get_daily_publication_statuses`, `get_stats`, `export_to_csv`) can reconstruct flat records from the nested structure as needed.
- **Large-scale note**: If the cache eventually grows to tens of thousands of links, SQLite (`links` + `publications` tables) would avoid rewriting the entire JSON file on every `add_publication()`.

## 4. `response_link` Extraction Bugs to Fix

- **`moduleContent.py` (`_extract_response_link_from_reply`)**:
  - Standardized `publishApi*` methods return `res_dict` (`{"success", "post_url", "error_message", "raw_response"}`), but `_extract_response_link_from_reply()` only checks raw API keys (`"url"`, `"link"`, `"permalink"`, `"web_url"`, `"id"`).
  - It should check `reply.get("post_url")` first and fall back to inspecting `reply.get("raw_response")`.
- **`moduleMastodon.py` (`publishApiPost`)**:
  - Currently sets `self.res_dict["post_url"] = self.getAttribute(res, "uri")`.
  - On Mastodon, `"uri"` is the ActivityPub URI (`.../users/fernand0/statuses/...`), whereas `"url"` is the public web link (`https://mastodon.social/@fernand0/117870723269699621`). It should prefer `"url"` with `"uri"` as fallback.
