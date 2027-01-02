"""Read the worker heartbeat without opening any database, object or listening port."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def inspect(home):
    report = home / "media-health.json"
    if not report.exists():
        if not home.exists() or not next((home / "generations").glob("*/objects.bin"), None):
            return []
        return ["MISSING"]
    if report.is_symlink() or not report.is_file() or report.stat().st_size > 8192:
        return ["INVALID"]
    try:
        data = json.loads(report.read_bytes())
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(data["at"])).total_seconds()
        if age < 0 or age > 180:
            return ["STALE"]
        issues = data["alerts"]
        if not isinstance(issues, list) or not set(issues) <= {
            "OFFLINE",
            "CAPACITY",
            "QUEUE",
            "STAGING",
            "BACKUP",
        }:
            return ["INVALID"]
        return issues
    except (KeyError, TypeError, ValueError, OSError):
        return ["INVALID"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path)
    issues = inspect(parser.parse_args().home)
    if issues:
        sys.exit("Original storage needs attention: " + ", ".join(issues))
