#!/usr/bin/env python3
"""Format a daily publication-status JSON report as plain text."""

import argparse
import json
import sys


def _service_statuses(status):
    result = []
    for service, publication_status in status.get("services", {}).items():
        if publication_status.get("today") and publication_status.get("previously"):
            state = "today+previously"
        elif publication_status.get("today"):
            state = "today"
        elif publication_status.get("previously"):
            state = "previously"
        else:
            state = "missing"
        result.append(f"{service}={state}")
    return ", ".join(result)


def _status_group(status):
    """Return the report group for a status."""
    published_services = {
        service
        for service, publication_status in status.get("services", {}).items()
        if publication_status.get("today") or publication_status.get("previously")
    }
    if len(published_services) == 1:
        return 2
    if not status.get("missing_services"):
        return 1
    return 0


def format_report(statuses):
    """Return an email-friendly plain-text report."""
    lines = ["Daily publication report", "=" * 25]

    ordered_statuses = sorted(
        enumerate(statuses),
        key=lambda item: (_status_group(item[1]), item[0]),
    )
    for _, status in ordered_statuses:
        lines.extend(
            [
                "",
                status.get("original_link", "(missing link)"),
                f"  {_service_statuses(status)}",
            ]
        )

    if not statuses:
        lines.extend(["", "No publications found."])

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(
        description="Format daily-status JSON as an email-friendly text report."
    )
    parser.add_argument(
        "input",
        nargs="?",
        default="-",
        help="JSON file to read, or - for standard input (default: -)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="-",
        help="Output text file, or - for standard output (default: -)",
    )
    args = parser.parse_args()

    try:
        if args.input == "-":
            statuses = json.load(sys.stdin)
        else:
            with open(args.input, encoding="utf-8") as input_file:
                statuses = json.load(input_file)
    except (OSError, json.JSONDecodeError) as error:
        parser.error(f"could not read JSON report: {error}")

    if not isinstance(statuses, list):
        parser.error("JSON report must contain a list of publication statuses")

    report = format_report(statuses)
    if args.output == "-":
        sys.stdout.write(report)
    else:
        try:
            with open(args.output, "w", encoding="utf-8") as output_file:
                output_file.write(report)
        except OSError as error:
            parser.error(f"could not write text report: {error}")


if __name__ == "__main__":
    main()
