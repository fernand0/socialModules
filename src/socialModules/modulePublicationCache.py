#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Module to manage a publication cache that stores:
- Publication title
- Original link
- Service response link (if available)
- Service where it was published
- Publication date
"""

import json
import logging
import os
import shutil
import sys
import tempfile
from datetime import datetime

from filelock import FileLock, Timeout

from socialModules.configMod import DATADIR


class PublicationCache:
    DEFAULT_PUBLICATION_SERVICES = (
        "smtp",
        "instapaper",
        "tumblr",
        "linkedin",
        "mastodon",
        "blsk",
    )

    def __init__(self, cache_file=None, timeout=10):
        """
        Initialize the publication cache

        Args:
            cache_file: File to store the cache. If not specified,
                       uses a default file in DATADIR.
            timeout: Timeout in seconds for acquiring the file lock.
        """
        if cache_file:
            self.cache_file = cache_file
        else:
            self.cache_file = os.path.join(DATADIR, "publication_cache.json")

        # Initialize file lock for concurrency control
        self.lock_file = self.cache_file + ".lock"
        self.lock = FileLock(self.lock_file, timeout=timeout)

        self.publications = self._load_cache()

    def _load_cache(self):
        """Load cache from file while holding the cache lock."""
        try:
            with self.lock:
                return self._load_cache_unlocked()
        except Timeout:
            logging.error("Could not acquire lock to load cache.")
            return {}

    def _load_cache_unlocked(self):
        """Load cache from file; the caller must hold the cache lock."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                logging.warning(
                    f"Error loading cache: {e}. Starting empty cache."
                )
                return {}
        return {}

    def _save_cache(self):
        """Atomically save cache to file; the caller must hold the lock."""
        temporary_file = None
        try:
            directory = os.path.dirname(self.cache_file) or "."
            os.makedirs(directory, exist_ok=True)

            file_descriptor, temporary_file = tempfile.mkstemp(
                dir=directory,
                prefix=".publication_cache.",
                suffix=".tmp",
                text=True,
            )
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as f:
                json.dump(self.publications, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())

            os.replace(temporary_file, self.cache_file)
            temporary_file = None
            return True
        except OSError as e:
            logging.error(f"Error saving cache: {e}")
            return False
        finally:
            if temporary_file and os.path.exists(temporary_file):
                os.unlink(temporary_file)

    def add_publication(
        self,
        title,
        original_link,
        service,
        source_service=None,
        response_link=None,
        publication_date=None,
        user=None,
    ):
        """
        Add a new publication to the cache in a thread-safe manner.

        Args:
            title: Publication title
            original_link: Original content link
            service: Service where it was published (twitter, facebook, etc.)
            source_service: Service from where the content was obtained (optional)
            response_link: Service response link (optional)
            publication_date: Publication date (optional, uses current date if not specified)
            user: User account used for publication (optional)

        Returns:
            str: Unique ID of the added publication, or None on failure.
        """
        try:
            with self.lock:
                # Read-modify-write atomically
                self.publications = self._load_cache_unlocked()

                if publication_date is None:
                    publication_date = datetime.now().isoformat()

                logging.info(
                    f"Adding publication with title: {title}, service: {service}, user: {user}"
                )

                # Generate unique ID based on timestamp and service
                pub_id = f"{service}_{int(datetime.now().timestamp())}"

                publication = {
                    "id": pub_id,
                    "title": title,
                    "original_link": original_link,
                    "source_service": source_service,
                    "service": service,
                    "user": user,
                    "response_link": response_link,
                    "publication_date": publication_date,
                }

                logging.debug(f"Publication data: {publication}")

                self.publications[pub_id] = publication

                if self._save_cache():
                    logging.info(f"Publication added: {title} in {service}")
                    return pub_id
                else:
                    logging.error(f"Error saving publication: {title}")
                    return None
        except Timeout:
            logging.error(
                "Could not acquire lock to add publication. Another process may be holding it."
            )
            return None

    def update_response_link(self, pub_id, response_link):
        """
        Update the response link of an existing publication in a thread-safe manner.

        Args:
            pub_id: Publication ID
            response_link: New response link

        Returns:
            bool: True if updated successfully
        """
        try:
            with self.lock:
                self.publications = self._load_cache_unlocked()
                if pub_id in self.publications:
                    self.publications[pub_id]["response_link"] = response_link
                    if self._save_cache():
                        logging.info(f"Response link updated for {pub_id}")
                        return True

                logging.warning(f"Publication {pub_id} not found")
                return False
        except Timeout:
            logging.error("Could not acquire lock to update response link.")
            return False

    def get_publication(self, pub_id):
        """
        Get a publication by its ID

        Args:
            pub_id: Publication ID

        Returns:
            dict: Publication data or None if it doesn't exist
        """
        return self.publications.get(pub_id)

    def get_publications_by_service(self, service):
        """
        Get all publications from a specific service

        Args:
            service: Service name

        Returns:
            list: List of publications from the service
        """
        return [pub for pub in self.publications.values() if pub["service"] == service]

    def get_publications_by_original_link(self, original_link):
        """
        Search publications by original link

        Args:
            original_link: Original link to search for

        Returns:
            list: List of publications with that original link
        """
        return [
            pub
            for pub in self.publications.values()
            if pub["original_link"] == original_link
        ]

    def get_publication_status(self, source_id, services=None):
        """
        Return publication status for the link belonging to a source entry.

        A source entry, such as ``slack_1234567890``, is used to find the
        original link. Subsequent entries for that same link are then grouped
        by service. The presence of a cache entry means the publication call
        succeeded; ``response_link`` may still be empty when the service does
        not return a public URL.

        Args:
            source_id: ID of the source publication in the cache.
            services: Services to check. Defaults to the supported fan-out
                services.

        Returns:
            dict: Status information, or None when source_id is unknown.
        """
        source = self.get_publication(source_id)
        if source is None:
            return None

        expected_services = tuple(services or self.DEFAULT_PUBLICATION_SERVICES)
        expected_services = tuple(service.lower() for service in expected_services)
        original_link = source.get("original_link")
        related_publications = self.get_publications_by_original_link(original_link)

        service_entries = {service: [] for service in expected_services}
        for publication in related_publications:
            publication_id = str(publication.get("id") or "")
            service = (
                publication_id.split("_", 1)[0].lower()
                if "_" in publication_id
                else ""
            )
            if not service:
                service = str(publication.get("service") or "").lower()
            if service in service_entries and publication.get("id") != source_id:
                service_entries[service].append(publication)

        published = {
            service: bool(entries) for service, entries in service_entries.items()
        }

        return {
            "source_id": source_id,
            "original_link": original_link,
            "published": any(published.values()),
            "services": published,
            "missing_services": [
                service for service, is_published in published.items() if not is_published
            ],
            "publications": [
                publication
                for entries in service_entries.values()
                for publication in entries
            ],
        }

    def get_publication_statuses(self, source_service="slack", services=None):
        """
        Return publication statuses for all source entries of a service.

        Args:
            source_service: Service identifying source entries, usually Slack.
            services: Services to check. Defaults to the supported fan-out
                services.

        Returns:
            list: Status dictionaries, ordered by publication date descending.
        """
        source_service = source_service.lower()
        source_publications = []
        for publication in self.get_all_publications():
            publication_id = str(publication.get("id") or "")
            service = (
                publication_id.split("_", 1)[0].lower()
                if "_" in publication_id
                else ""
            )
            if not service:
                service = str(publication.get("service") or "").lower()
            if service == source_service:
                source_publications.append(publication)

        return [
            status
            for status in (
                self.get_publication_status(publication.get("id"), services)
                for publication in source_publications
            )
            if status is not None
        ]

    def get_daily_publication_statuses(self, publication_date=None, services=None):
        """
        Return status for each unique link published on a date.

        Each service is classified independently as published on the requested
        date, published before it, or not published in the cache.

        Args:
            publication_date: Date to inspect as ``YYYY-MM-DD``. Defaults to
                today.
            services: Services to check. Defaults to the supported fan-out
                services.

        Returns:
            list: Status dictionaries in cache publication order.
        """
        if publication_date is None:
            report_date = datetime.now().date()
        elif isinstance(publication_date, datetime):
            report_date = publication_date.date()
        else:
            report_date = datetime.strptime(
                str(publication_date)[:10], "%Y-%m-%d"
            ).date()

        all_publications = self.get_all_publications(reverse=False)
        if services:
            expected_services = tuple(service.lower() for service in services)
        else:
            expected_services = tuple(self.DEFAULT_PUBLICATION_SERVICES)
        links = {}

        for publication in all_publications:
            publication_id = str(publication.get("id") or "")
            service = (
                publication_id.split("_", 1)[0].lower()
                if "_" in publication_id
                else ""
            )
            if not service:
                service = str(publication.get("service") or "").lower()

            date_value = str(publication.get("publication_date") or "")
            if date_value[:10] != report_date.isoformat():
                continue

            original_link = publication.get("original_link")
            if original_link and original_link not in links:
                links[original_link] = publication

        statuses = []
        for original_link, source in links.items():
            published_today = {service: False for service in expected_services}
            published_previously = {service: False for service in expected_services}

            for publication in self.get_publications_by_original_link(original_link):
                publication_id = str(publication.get("id") or "")
                service = (
                    publication_id.split("_", 1)[0].lower()
                    if "_" in publication_id
                    else ""
                )
                if not service:
                    service = str(publication.get("service") or "").lower()
                if service not in published_today:
                    continue

                date_value = str(publication.get("publication_date") or "")
                if date_value[:10] == report_date.isoformat():
                    published_today[service] = True
                elif date_value[:10] < report_date.isoformat():
                    published_previously[service] = True

            statuses.append(
                {
                    "source_id": source.get("id"),
                    "original_link": original_link,
                    "publication_date": report_date.isoformat(),
                    "services": {
                        service: {
                            "today": published_today[service],
                            "previously": published_previously[service],
                        }
                        for service in expected_services
                    },
                    "published_today": [
                        service
                        for service in expected_services
                        if published_today[service]
                    ],
                    "published_previously": [
                        service
                        for service in expected_services
                        if published_previously[service]
                    ],
                    "missing_services": [
                        service
                        for service in expected_services
                        if not published_today[service]
                        and not published_previously[service]
                    ],
                }
            )

        return statuses

    def search_publications(self, query, field="title"):
        """
        Search publications by text in a specific field

        Args:
            query: Text to search for
            field: Field to search in ('title', 'original_link', 'service')

        Returns:
            list: List of matching publications
        """
        results = []
        query_lower = query.lower()

        for pub in self.publications.values():
            if field in pub and query_lower in str(pub[field]).lower():
                results.append(pub)

        return results

    def delete_publication(self, pub_id):
        """
        Delete a publication from the cache in a thread-safe manner.

        Args:
            pub_id: ID of the publication to delete

        Returns:
            bool: True if deleted successfully
        """
        try:
            with self.lock:
                self.publications = self._load_cache_unlocked()
                if pub_id in self.publications:
                    del self.publications[pub_id]
                    if self._save_cache():
                        logging.info(f"Publication {pub_id} deleted")
                        return True

                logging.warning(f"Publication {pub_id} not found for deletion")
                return False
        except Timeout:
            logging.error("Could not acquire lock to delete publication.")
            return False

    def get_all_publications(self, sort_by="publication_date", reverse=True):
        """
        Get all publications sorted

        Args:
            sort_by: Field to sort by
            reverse: Whether to sort in descending order

        Returns:
            list: Sorted list of publications
        """
        publications = list(self.publications.values())

        try:
            publications.sort(key=lambda x: x.get(sort_by, ""), reverse=reverse)
        except (TypeError, KeyError):
            logging.warning(f"Could not sort by {sort_by}")

        return publications

    def get_stats(self):
        """
        Get cache statistics

        Returns:
            dict: Publication statistics by service
        """
        stats = {}

        for pub in self.publications.values():
            service = pub["service"]
            if service not in stats:
                stats[service] = {
                    "total": 0,
                    "with_response_link": 0,
                    "without_response_link": 0,
                }

            stats[service]["total"] += 1

            if pub.get("response_link"):
                stats[service]["with_response_link"] += 1
            else:
                stats[service]["without_response_link"] += 1

        return stats

    def export_to_csv(self, filename=None):
        """
        Export publications to a CSV file

        Args:
            filename: CSV filename (optional)

        Returns:
            str: Path of the created file or None if there was an error
        """
        import csv

        if filename is None:
            filename = os.path.join(DATADIR, "publications_export.csv")

        try:
            with open(filename, "w", newline="", encoding="utf-8") as csvfile:
                fieldnames = [
                    "id",
                    "title",
                    "original_link",
                    "source_service",
                    "service",
                    "user",
                    "response_link",
                    "publication_date",
                ]
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                writer.writeheader()
                for pub in self.publications.values():
                    row = {field: pub.get(field, "") for field in fieldnames}
                    writer.writerow(row)

            logging.info(f"Publications exported to {filename}")
            return filename

        except IOError as e:
            logging.error(f"Error exporting to CSV: {e}")
            return None

    def show_info(self):
        """Display information about the cache file and location"""

        print("=== Cache Information ===\n")

        cache_file = self.cache_file

        print(f"Cache file location: {cache_file}")
        print(f"DATADIR: {DATADIR})")
        print(f"Cache file exists: {os.path.exists(cache_file)}")

        if os.path.exists(cache_file):
            # File size
            size_bytes = os.path.getsize(cache_file)
            size_kb = size_bytes / 1024
            size_mb = size_kb / 1024

            if size_mb > 1:
                size_str = f"{size_mb:.2f} MB"
            elif size_kb > 1:
                size_str = f"{size_kb:.2f} KB"
            else:
                size_str = f"{size_bytes} bytes"

            print(f"Cache file size: {size_str}")

            # Last modified
            mtime = os.path.getmtime(cache_file)
            last_modified = datetime.fromtimestamp(mtime)
            print(f"Last modified: {last_modified}")

            # Number of publications
            publications = self.get_all_publications()
            print(f"Total publications: {len(publications)}")

            # Statistics by service
            stats = self.get_stats()
            if stats:
                print("\nPublications by service:")
                for service, data in stats.items():
                    print(f"  {service}: {data['total']} publications")
        else:
            print(
                "Cache file does not exist yet (will be created on first publication)"
            )

        print()

    def backup(self):
        """Create a backup of the cache file"""

        print("=== Backup Cache ===\n")

        cache_file = self.cache_file

        if not os.path.exists(cache_file):
            print("No cache file to backup")
            return False

        # Create backup filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = f"{cache_file}.backup_{timestamp}"

        try:
            shutil.copy2(cache_file, backup_file)
            print(f"✓ Cache backed up to: {backup_file}")

            # Show backup info
            size_bytes = os.path.getsize(backup_file)
            print(f"  Backup size: {size_bytes} bytes")

            return backup_file

        except Exception as e:
            print(f"✗ Backup failed: {e}")
            return False

    def restore(self, backup_file):
        """Restore cache from a backup file in a thread-safe manner."""

        print(f"=== Restore Cache from {backup_file} ===\\n")

        if not os.path.exists(backup_file):
            print(f"Backup file not found: {backup_file}")
            return False

        cache_file = self.cache_file

        try:
            with self.lock:
                # Create backup of current cache if it exists
                if os.path.exists(cache_file):
                    current_backup = f"{cache_file}.before_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    shutil.copy2(cache_file, current_backup)
                    print(f"Current cache backed up to: {current_backup}")

                # Restore from backup
                shutil.copy2(backup_file, cache_file)
                print(f"✓ Cache restored from: {backup_file}")

                # Verify restoration
                self.publications = self._load_cache_unlocked()
                publications = self.get_all_publications()
                print(f"  Restored {len(publications)} publications")

                return True
        except Timeout:
            logging.error("Could not acquire lock to restore the cache.")
            return False
        except Exception as e:
            print(f"✗ Restore failed: {e}")
            return False

    def export_formats(self):
        """Export cache to different formats"""

        print("=== Export Cache ===\n")

        publications = self.get_all_publications()

        if not publications:
            print("No publications to export")
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Export to CSV
        csv_file = self.export_to_csv(f"publications_export_{timestamp}.csv")
        if csv_file:
            print(f"✓ Exported to CSV: {csv_file}")

        # Export to JSON (pretty formatted)
        json_file = f"publications_export_{timestamp}.json"
        try:
            with open(json_file, "w", encoding="utf-8") as f:
                json.dump(publications, f, indent=2, ensure_ascii=False, default=str)
            print(f"✓ Exported to JSON: {json_file}")
        except Exception as e:
            print(f"✗ JSON export failed: {e}")

        # Export summary
        summary_file = f"publications_summary_{timestamp}.txt"
        try:
            with open(summary_file, "w", encoding="utf-8") as f:
                f.write("PUBLICATION CACHE SUMMARY\n")
                f.write("=" * 50 + "\n\n")

                stats = self.get_stats()
                f.write(f"Total publications: {len(publications)}\n")
                f.write(f"Export date: {datetime.now()}\n\n")

                f.write("Publications by service:\n")
                for service, data in stats.items():
                    f.write(f"  {service}: {data['total']} publications\n")

                f.write("\nRecent publications:\n")
                for pub in publications[-10:]:
                    source_info = (
                        f"{pub.get('source_service', '?')} -> "
                        if pub.get("source_service")
                        else ""
                    )
                    f.write(
                        f"  {pub['publication_date']}: {pub['title']} ({source_info}{pub['service']})\n"
                    )

            print(f"✓ Exported summary: {summary_file}")

        except Exception as e:
            print(f"✗ Summary export failed: {e}")

    def clean(self):
        """Clean old or invalid entries from cache in a thread-safe manner."""

        print("=== Clean Cache ===\n")

        try:
            with self.lock:
                publications = self._load_cache_unlocked().values()

                if not publications:
                    print("No publications to clean")
                    return

                original_count = len(publications)
                cleaned_count = 0

                # Remove entries without required fields
                valid_publications = []
                for pub in publications:
                    if (
                        pub.get("title")
                        and pub.get("original_link")
                        and pub.get("service")
                    ):
                        valid_publications.append(pub)
                    else:
                        cleaned_count += 1
                        print(f"Removed invalid entry: {pub.get('id', 'unknown')}")

                if cleaned_count > 0:
                    # Update cache with cleaned data
                    self.publications = {pub["id"]: pub for pub in valid_publications}
                    self._save_cache()

                    print(f"✓ Cleaned {cleaned_count} invalid entries")
                    print(f"  Before: {original_count} publications")
                    print(f"  After: {len(valid_publications)} publications")
                else:
                    print("✓ No invalid entries found - cache is clean")
        except Timeout:
            logging.error("Could not acquire lock to clean the cache.")

    def show_statistics(self):
        """Show detailed cache statistics"""
        from collections import defaultdict
        from urllib.parse import urlparse

        print("=== Cache Statistics ===\n")

        publications = self.get_all_publications()

        if not publications:
            print("No publications in cache")
            return

        # Basic stats
        print(f"Total publications: {len(publications)}")

        # By site
        stats = self.get_stats()
        print("\nBy service:")
        for service, data in stats.items():
            success_rate = (
                (data["with_response_link"] / data["total"] * 100)
                if data["total"] > 0
                else 0
            )
            print(
                f"  {service}: {data['total']} total, {data['with_response_link']} with links ({success_rate:.1f}%)"
            )

        # By domain
        domain_counts = defaultdict(int)
        for pub in publications:
            link = pub.get("original_link")
            if link:
                try:
                    domain = urlparse(link).netloc
                    if domain:
                        domain_counts[domain] += 1
                except Exception:
                    pass  # Ignore parsing errors

        if domain_counts:
            print("\nBy domain:")
            sorted_domains = sorted(
                domain_counts.items(), key=lambda x: x[1], reverse=True
            )
            for domain, count in sorted_domains:
                print(f"  {domain}: {count} publications")

        # By date
        by_date = defaultdict(int)

        for pub in publications:
            try:
                date_str = pub["publication_date"][:10]  # YYYY-MM-DD
                by_date[date_str] += 1
            except Exception:
                by_date["unknown"] += 1

        print("\nBy date (last 7 days):")
        sorted_dates = sorted(by_date.items(), reverse=True)
        for date, count in sorted_dates[:7]:
            print(f"  {date}: {count} publications")

        # Most active links
        link_counts = defaultdict(int)
        for pub in publications:
            link_counts[pub.get("original_link", "unknown")] += 1

        print("\nMost published links:")
        sorted_links = sorted(link_counts.items(), key=lambda x: x[1], reverse=True)
        for link, count in sorted_links[:5]:
            if count > 1:
                print(f"  {count}x: {link}")

    def list_backups(self):
        """List available backup files"""

        print("=== Available Backup Files ===\n")

        cache_dir = os.path.dirname(self.cache_file)
        cache_name = os.path.basename(self.cache_file)

        backup_files = []

        try:
            for file in os.listdir(cache_dir):
                if file.startswith(cache_name) and "backup" in file:
                    backup_path = os.path.join(cache_dir, file)
                    mtime = os.path.getmtime(backup_path)
                    size = os.path.getsize(backup_path)
                    backup_files.append((file, mtime, size))

            if backup_files:
                backup_files.sort(key=lambda x: x[1], reverse=True)  # Sort by date

                for i, (file, mtime, size) in enumerate(backup_files, 1):
                    date_str = datetime.fromtimestamp(mtime).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                    size_str = f"{size} bytes" if size < 1024 else f"{size/1024:.1f} KB"
                    print(f"{i}. {file}")
                    print(f"   Date: {date_str}, Size: {size_str}")
            else:
                print("No backup files found")

        except Exception as e:
            print(f"Error listing backups: {e}")

    def interactive_restore(self):
        """Interactive backup restoration"""

        print("=== Restore from Backup ===\n")

        cache_dir = os.path.dirname(self.cache_file)

        # List backups
        self.list_backups()

        backup_file = input("\nEnter backup filename (or full path): ").strip()

        if not backup_file:
            print("No file specified")
            return

        # If just filename, assume it's in cache directory
        if not os.path.dirname(backup_file):
            backup_file = os.path.join(cache_dir, backup_file)

        if not os.path.exists(backup_file):
            print(f"Backup file not found: {backup_file}")
            return

        # Confirm restoration
        confirm = input(
            f"Restore from {backup_file}? This will replace current cache (y/N): "
        ).lower()

        if confirm == "y":
            self.restore(backup_file)
        else:
            print("Restoration cancelled")

    def show_publication_status(self):
        """Interactively show the publication status for a source entry."""
        source_id = input(
            "\nEnter source publication ID (for example slack_1234567890): "
        ).strip()
        if not source_id:
            print("No source publication ID provided")
            return

        status = self.get_publication_status(source_id)
        if status is None:
            print(f"Publication not found: {source_id}")
            return

        print(f"\nOriginal link: {status['original_link']}")
        print(f"Published to at least one service: {status['published']}")
        print("\nService status:")
        for service, published in status["services"].items():
            print(f"  {service}: {'published' if published else 'not published'}")

        if status["publications"]:
            print("\nPublication entries:")
            for publication in status["publications"]:
                print(
                    f"  {publication.get('id')}: "
                    f"{publication.get('response_link') or 'No response link'}"
                )

    def show_publication_statuses(self):
        """Interactively show publication status for all source entries."""
        source_service = (
            input("\nSource service (default: slack): ").strip().lower() or "slack"
        )
        statuses = self.get_publication_statuses(source_service)
        if not statuses:
            print(f"No publications found for source service: {source_service}")
            return

        print(f"\nPublication status for {len(statuses)} {source_service} entries:")
        for status in statuses:
            service_status = ", ".join(
                f"{service}={'yes' if published else 'no'}"
                for service, published in status["services"].items()
            )
            date = status['publications'][0]['publication_date'] if status['publications'] else ""
            print(f"\n({date}) {status['source_id']}: {status['original_link']}")
            print(f"  {service_status}")

    def show_daily_publication_statuses(self):
        """Interactively show publication status for links published one day."""
        publication_date = input(
            "\nPublication date (YYYY-MM-DD, default: today): "
        ).strip() or None
        try:
            statuses = self.get_daily_publication_statuses(publication_date)
        except ValueError:
            print("Invalid publication date; use YYYY-MM-DD")
            return

        report_date = publication_date or datetime.now().date().isoformat()
        if not statuses:
            print(f"No links found for publication date: {report_date}")
            return

        print(
            f"\nPublication status for {len(statuses)} links on {report_date}:"
        )
        for status in statuses:
            print(f"\n{status['original_link']}")
            service_status = []
            for service, publication_status in status["services"].items():
                if publication_status["today"] and publication_status["previously"]:
                    state = "today+previously"
                elif publication_status["today"]:
                    state = "today"
                elif publication_status["previously"]:
                    state = "previously"
                else:
                    state = "missing"
                service_status.append(f"{service}={state}")
            print(f"  {', '.join(service_status)}")


def interactive_menu():
    """Interactive menu for cache management"""

    cache = PublicationCache()

    while True:
        print("\n" + "=" * 50)
        print("PUBLICATION CACHE MANAGEMENT")
        print("=" * 50)
        print("1. Show cache information")
        print("2. Show cache statistics")
        print("3. Backup cache")
        print("4. Export cache (CSV, JSON, summary)")
        print("5. Clean cache")
        print("6. List backup files")
        print("7. Restore from backup")
        print("8. Check publication status")
        print("9. Check all publication statuses")
        print("10. Check daily publication statuses")
        print("0. Exit")
        print()

        choice = input("Select option (0-10): ").strip()

        if choice == "0":
            print("Goodbye!")
            break
        elif choice == "1":
            cache.show_info()
        elif choice == "2":
            cache.show_statistics()
        elif choice == "3":
            cache.backup()
        elif choice == "4":
            cache.export_formats()
        elif choice == "5":
            cache.clean()
        elif choice == "6":
            cache.list_backups()
        elif choice == "7":
            cache.interactive_restore()
        elif choice == "8":
            cache.show_publication_status()
        elif choice == "9":
            cache.show_publication_statuses()
        elif choice == "10":
            cache.show_daily_publication_statuses()
        else:
            print("Invalid option. Please try again.")


def main():
    """Main function for CLI operations"""

    # Configure logging (if not already configured)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )

    cache = PublicationCache()  # Create an instance here

    if len(sys.argv) > 1:
        command = sys.argv[1].lower()

        if command == "info":
            cache.show_info()
        elif command == "stats":
            cache.show_statistics()
        elif command == "backup":
            cache.backup()
        elif command == "export":
            cache.export_formats()
        elif command == "clean":
            cache.clean()
        elif command == "list-backups":
            cache.list_backups()
        elif command == "list-by-service":
            if len(sys.argv) > 2:
                service = sys.argv[2]
                publications = cache.get_publications_by_service(service)
                publications.sort(
                    key=lambda x: x.get("publication_date", ""), reverse=True
                )

                print(f"--- Latest publications for service: {service} ---")
                if not publications:
                    print("No publications found.")

                for pub in publications:
                    print(f"  Date: {pub.get('publication_date')}")
                    print(f"  Title: {pub.get('title')}")
                    print(f"  Original Link: {pub.get('original_link')}")
                    print(f"  Response Link: {pub.get('response_link')}")
                    print("-" * 20)
            else:
                print(
                    "Usage: python3 src/socialModules/modulePublicationCache.py list-by-service <service_name>"
                )
                return 1
        elif command == "restore":  # Add restore command
            if len(sys.argv) > 2:
                backup_file = sys.argv[2]
                cache.restore(backup_file)
            else:
                print("Usage: python modulePublicationCache.py restore <backup_file>")
                return 1
        elif command == "status":
            if len(sys.argv) > 2:
                status = cache.get_publication_status(sys.argv[2])
                if status is None:
                    print(f"Publication not found: {sys.argv[2]}")
                    return 1
                print(json.dumps(status, indent=2, ensure_ascii=False))
            else:
                print(
                    "Usage: python3 src/socialModules/modulePublicationCache.py "
                    "status <source_id>"
                )
                return 1
        elif command == "status-all":
            source_service = sys.argv[2] if len(sys.argv) > 2 else "slack"
            statuses = cache.get_publication_statuses(source_service)
            print(json.dumps(statuses, indent=2, ensure_ascii=False))
        elif command == "daily-status":
            publication_date = sys.argv[2] if len(sys.argv) > 2 else None
            try:
                statuses = cache.get_daily_publication_statuses(publication_date)
            except ValueError:
                print("Usage: python3 src/socialModules/modulePublicationCache.py "
                      "daily-status [YYYY-MM-DD]")
                return 1
            print(json.dumps(statuses, indent=2, ensure_ascii=False))
        else:
            print(f"Unknown command: {command}")
            print(
                "Available commands: info, stats, backup, export, clean, "
                "list-backups, restore, list-by-service, status, status-all, "
                "daily-status"
            )
            return 1
    else:
        interactive_menu()  # Call the interactive menu

    return 0


if __name__ == "__main__":
    sys.exit(main())
