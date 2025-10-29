"""CSV tracker helpers for job applications."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .job_ingest import JobListing


TRACKER_FIELDS = [
    "Created Date",
    "Status",
    "Company Name",
    "Job Title",
    "Job Description URL",
    "URL Hash",
    "Last Updated",
    "Next Steps",
    "Notes",
]


@dataclass
class TrackerRecord: # pylint: disable=too-many-instance-attributes
    company: str
    job_title: str
    url: Optional[str]
    url_hash: str
    status: str
    created_date: str
    last_updated: str
    next_steps: str = ""
    notes: str = ""


def _load_existing(path: Path) -> Dict[Tuple[str, str, str], Dict[str, str]]:
    if not path.exists():
        return {}

    records: Dict[Tuple[str, str, str], Dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            key = (
                (row.get("Company Name") or "").lower(),
                (row.get("Job Title") or "").lower(),
                (row.get("URL Hash") or "").lower(),
            )
            records[key] = row
    return records


def _write_records(path: Path, records: List[Dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=TRACKER_FIELDS)
        writer.writeheader()
        for record in records:
            writer.writerow(record)


def update_tracker(
    tracker_path: Path,
    job_listing: JobListing,
    url_hash: str,
    status: str = "Created",
    next_steps: str = "",
    notes: str = "",
) -> TrackerRecord:
    """Insert or update a tracker row for the job listing."""
    now = utc_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


    existing = _load_existing(tracker_path)

    key = (
        job_listing.company.lower(),
        job_listing.job_title.lower(),
        url_hash.lower(),
    )

    record = existing.get(key)

    if record:
        record["Status"] = status or record.get("Status") or "Created"
        record["Last Updated"] = now
        record["Next Steps"] = next_steps or record.get("Next Steps", "")
        record["Notes"] = notes or record.get("Notes", "")
    else:
        record = {
            "Created Date": now,
            "Status": status or "Created",
            "Company Name": job_listing.company,
            "Job Title": job_listing.job_title,
            "Job Description URL": job_listing.url or "",
            "URL Hash": url_hash,
            "Last Updated": now,
            "Next Steps": next_steps,
            "Notes": notes,
        }
    existing[key] = record

    _write_records(tracker_path, list(existing.values()))

    return TrackerRecord(
        company=record["Company Name"],
        job_title=record["Job Title"],
        url=record.get("Job Description URL") or job_listing.url,
        url_hash=record["URL Hash"],
        status=record["Status"],
        created_date=record["Created Date"],
        last_updated=record["Last Updated"],
        next_steps=record.get("Next Steps", ""),
        notes=record.get("Notes", ""),
    )
