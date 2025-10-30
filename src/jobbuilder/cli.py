"""Command line interface for JobBuilder automation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .generator import debug_openai_package, generate_package
from .job_ingest import JobListing, job_from_text, load_job_listings
from .resume_sources import ResumeAssets, load_resume_assets


def _ensure_metadata(job: JobListing, fallback_company: str, fallback_title: str) -> JobListing:
    if not job.company:
        job.company = fallback_company or "Unknown Company"
    if not job.job_title:
        job.job_title = fallback_title or "Unknown Role"
    return job


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate custom resumes, cover letters, and tracker entries.")
    parser.add_argument("--urls-file", type=Path, help="CSV file with columns: company, job_title, url")
    parser.add_argument("--use-stdin", action="store_true", help="Read a job description from STDIN.")
    parser.add_argument("--company", type=str, default="", help="Company name fallback when not provided in input.")
    parser.add_argument("--job-title", type=str, default="", help="Job title fallback when not provided in input.")
    parser.add_argument("--url", type=str, default="", help="Job description URL (used when reading text inputs).")
    parser.add_argument("--output-dir", type=Path, default=Path("CustomResume"),
                        help="Directory for generated DOCX files.")
    parser.add_argument("--tracker", type=Path, default=Path("Tracker.csv"), help="CSV file tracking applications.")
    parser.add_argument("--base-resume-dir", type=Path, default=Path("BaseResume"),
                        help="Directory containing resume markdown sources.")
    parser.add_argument(
        "--debug-openai",
        action="store_true",
        help="Print the OpenAI request messages instead of generating files.",
    )
    return parser


def _prompt_for_description() -> str:
    print("PASTE Job Description | END >>>", flush=True)
    lines: list[str] = []
    for line in sys.stdin:
        if line.strip() == "END":
            break
        lines.append(line.rstrip("\n"))
    return "\n".join(lines).strip()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        resume_assets: ResumeAssets = load_resume_assets(args.base_resume_dir)
    except FileNotFoundError as exc:
        parser.error(str(exc))
        return 2

    job_listings = load_job_listings(
        urls_file=args.urls_file,
        read_stdin=args.use_stdin,
        company=args.company or None,
        job_title=args.job_title or None,
        url=args.url or None,
    )

    if not job_listings and not args.urls_file and not args.use_stdin:
        description_text = _prompt_for_description()
        if description_text:
            job_listings.append(
                job_from_text(
                    text=description_text,
                    company=args.company or "Unknown Company",
                    job_title=args.job_title or "Unknown Role",
                    url=args.url or None,
                    source="prompt",
                )
            )

    if not job_listings:
        parser.error("No job descriptions provided. Supply --urls-file, --use-stdin, or paste a description when prompted.")
        return 2

    if args.debug_openai:
        for job in job_listings:
            job = _ensure_metadata(job, args.company, args.job_title)
            debug_openai_package(
                job_listing=job,
                resume_assets=resume_assets,
                output_dir=args.output_dir,
            )
        return 0

    results = []

    for job in job_listings:
        job = _ensure_metadata(job, args.company, args.job_title)
        result = generate_package(
            job_listing=job,
            resume_assets=resume_assets,
            output_dir=args.output_dir,
            tracker_path=args.tracker,
        )
        results.append(result)

    for result in results:
        print(f"Generated resume: {result.resume_path}")
        print(f"Generated cover letter: {result.cover_letter_path}")
        print(f"Updated tracker: {result.tracker_path}")
        print(f"Top keywords: {', '.join(result.keywords[:5])}")
        print("-" * 40)

    return 0


if __name__ == "__main__":  # pragma: no cover - manual invocation
    sys.exit(main())
