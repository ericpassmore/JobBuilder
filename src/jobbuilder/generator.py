"""Workflow orchestrator for generating resumes, cover letters, and tracker updates."""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .docx_writer import create_cover_letter_docx, create_resume_docx
from .job_ingest import JobListing
from .keywords import extract_keywords
from .resume_sources import ResumeAssets
from .tracker import update_tracker


def _sanitize_for_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value.strip())
    cleaned = cleaned.strip("_")
    return cleaned or "job"


def _hash_url(url: str | None) -> str:
    if not url:
        return "user_provided"
    return str(zlib.adler32(url.encode("utf-8")) & 0xFFFFFFFF)


@dataclass
class GenerationResult:
    resume_path: Path
    cover_letter_path: Path
    tracker_path: Path
    keywords: List[str]


def generate_package(
    job_listing: JobListing,
    resume_assets: ResumeAssets,
    output_dir: Path,
    tracker_path: Path,
) -> GenerationResult:
    """Produce tailored resume + cover letter and update the tracker."""

    keywords = extract_keywords(job_listing.description)
    headline_keywords = keywords[:3]

    url_hash = _hash_url(job_listing.url)

    safe_company = _sanitize_for_filename(job_listing.company or "company")
    safe_title = _sanitize_for_filename(job_listing.job_title or "role")

    resume_filename = f"{safe_company}_{safe_title}_{url_hash}.docx"
    resume_path = output_dir / resume_filename

    cover_letter_filename = f"{safe_company}_{safe_title}_{url_hash}_cover_letter.docx"
    cover_letter_path = output_dir / cover_letter_filename

    create_resume_docx(
        output_path=resume_path,
        resume_assets_text=resume_assets.primary_resume,
        supporting_docs=resume_assets.supporting_docs,
        job_listing=job_listing,
        keywords=headline_keywords,
    )

    create_cover_letter_docx(
        output_path=cover_letter_path,
        resume_assets_text=resume_assets.primary_resume,
        job_listing=job_listing,
        keywords=headline_keywords,
    )

    notes = "; ".join(keywords[:8])
    update_tracker(
        tracker_path=tracker_path,
        job_listing=job_listing,
        url_hash=url_hash,
        status="Created",
        next_steps="",
        notes=notes,
    )

    return GenerationResult(
        resume_path=resume_path,
        cover_letter_path=cover_letter_path,
        tracker_path=tracker_path,
        keywords=keywords,
    )
