"""Utilities for ingesting job descriptions from URLs, files, or stdin."""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

import requests
from bs4 import BeautifulSoup


@dataclass
class JobListing:
    company: str
    job_title: str
    description: str
    url: Optional[str] = None
    source: str = ""


def fetch_job_description(url: str, timeout: float = 10.0) -> str:
    """Fetch a job description from a URL and return cleaned text."""

    response = requests.get(url, timeout=timeout)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # Remove script/style tags that add noise.
    for tag in soup(["script", "style", "noscript"]):
        tag.extract()

    text = soup.get_text(separator="\n")
    clean_lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(clean_lines)


def _read_urls_file(
    urls_path: Path,
    default_company: Optional[str] = None,
    default_job_title: Optional[str] = None,
) -> Iterable[JobListing]:
    """Read a CSV file of job URLs with optional metadata."""

    with urls_path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            url = (row.get("url") or row.get("URL") or "").strip()
            if not url:
                continue

            company = (row.get("company") or row.get("Company") or default_company or "").strip()
            job_title = (
                row.get("job_title")
                or row.get("title")
                or row.get("JobTitle")
                or default_job_title
                or ""
            ).strip()

            try:
                description = fetch_job_description(url)
            except requests.RequestException as exc:  # pragma: no cover - network errors
                description = f"Unable to fetch job description from {url}: {exc}"

            yield JobListing(
                company=company,
                job_title=job_title,
                description=description,
                url=url,
                source=f"urls_file:{urls_path.name}",
            )


def job_from_text(
    text: str,
    company: str,
    job_title: str,
    url: Optional[str] = None,
    source: str = "stdin",
) -> JobListing:
    """Create a JobListing from plain text input."""

    return JobListing(
        company=company,
        job_title=job_title,
        description=text,
        url=url,
        source=source,
    )


def load_job_listings(
    urls_file: Optional[Path] = None,
    description_file: Optional[Path] = None,
    read_stdin: bool = False,
    company: Optional[str] = None,
    job_title: Optional[str] = None,
    url: Optional[str] = None,
) -> List[JobListing]:
    """
    Load job listings from the configured sources.

    - urls_file: CSV with columns (url, company?, job_title?)
    - description_file: plaintext markdown with job description
    - read_stdin: read entire stdin stream as job description text
    """

    listings: List[JobListing] = []

    if urls_file:
        listings.extend(_read_urls_file(urls_file, default_company=company, default_job_title=job_title))

    if description_file:
        text = description_file.read_text(encoding="utf-8")
        listings.append(
            job_from_text(
                text=text,
                company=company or "Unknown Company",
                job_title=job_title or "Unknown Role",
                url=url,
                source=f"file:{description_file.name}",
            )
        )

    if read_stdin:
        stdin_text = sys.stdin.read().strip()
        if stdin_text:
            listings.append(
                job_from_text(
                    text=stdin_text,
                    company=company or "Unknown Company",
                    job_title=job_title or "Unknown Role",
                    url=url,
                    source="stdin",
                )
            )

    return listings
