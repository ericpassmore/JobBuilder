"""Generate DOCX files via OpenAI chat completions."""

from __future__ import annotations

import base64
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from openai import OpenAI

from .job_ingest import JobListing
from .resume_sources import parse_contact_block

PROMPT_SPEC_PATH = Path("PromptSpecification.md")
DEFAULT_MODEL = os.environ.get("JOBBUILDER_OPENAI_MODEL", "gpt-5-mini")

_CLIENT: Optional[OpenAI] = None

BASE_SYSTEM_PROMPT = (
    "You are an executive resume and cover letter writer. "
    "You must return the final document encoded as Base64 encoded binary of a .docx file. "
    "Respond ONLY with a single line starting with 'DOCX_BASE64:' followed by the encoded data. "
    "Do not wrap the data, add explanations, or include any extra text."
)


def _load_prompt_spec() -> str:
    if PROMPT_SPEC_PATH.exists():
        return PROMPT_SPEC_PATH.read_text(encoding="utf-8")
    return ""


def _get_openai_client() -> OpenAI:
    global _CLIENT  # pylint: disable=global-statement
    if _CLIENT is None:
        load_dotenv()
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set. Provide it in the environment or .env file.")
        _CLIENT = OpenAI(api_key=api_key)
    return _CLIENT


def _extract_base64_payload(content: str) -> bytes:
    match = re.search(r"DOCX_BASE64:\s*([A-Za-z0-9+/=\s]+)", content)
    if not match:
        raise ValueError("OpenAI response did not include DOCX_BASE64 data.")
    encoded = re.sub(r"\s+", "", match.group(1))
    try:
        return base64.b64decode(encoded)
    except base64.binascii.Error as exc:
        raise ValueError("Failed to decode DOCX Base64 payload.") from exc


def _request_docx(messages: List[Dict[str, str]]) -> bytes:
    client = _get_openai_client()
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        temperature=0.2,
        messages=messages,
    )
    content = response.choices[0].message.content or ""
    return _extract_base64_payload(content)


def _format_supporting_docs(docs: Dict[str, str]) -> str:
    if not docs:
        return "No additional supporting documents."
    parts: List[str] = []
    for name, text in docs.items():
        parts.append(f"{name}:\n{text}")
    return "\n\n".join(parts)


def _summarize_keyword_details(
    keyword_terms: List[str],
    keyword_details: Optional[List[Dict[str, Any]]] = None,
    max_items: int = 5,
) -> str:
    if not keyword_terms:
        return "None provided"
    if not keyword_details:
        return ", ".join(keyword_terms)

    lines: List[str] = []
    used = 0

    for detail in keyword_details:
        term = detail.get("term")
        if not term:
            continue
        tag = detail.get("type")
        tag_note = f" ({tag})" if tag and tag != "other" else ""

        evidence = detail.get("evidence") or []
        snippet = ""
        if evidence:
            first = evidence[0]
            section = (first.get("section") or "").strip()
            sentence = (first.get("sentence") or "").strip()
            sentence = re.sub(r"\s+", " ", sentence)
            section = re.sub(r"\s+", " ", section)
            if sentence and section:
                snippet = f"{section}: {sentence}"
            elif sentence:
                snippet = sentence
            elif section:
                snippet = section
        snippet = snippet.strip()
        if snippet:
            snippet = snippet[:160]
            lines.append(f"- {term}{tag_note}: {snippet}")
        else:
            lines.append(f"- {term}{tag_note}")

        used += 1
        if used >= max_items:
            break

    if not lines:
        return ", ".join(keyword_terms)
    return "\n".join(lines)


def create_resume_docx(
    output_path: Path,
    resume_assets_text: str,
    supporting_docs: Dict[str, str],
    job_listing: JobListing,
    keywords: List[str],
    keyword_details: Optional[List[Dict[str, Any]]] = None,
) -> None:
    contact = parse_contact_block(resume_assets_text)
    prompt_spec = _load_prompt_spec()

    user_prompt = "\n".join(
        [
            "Create a tailored resume using the provided data.",
            "",
            "CONTACT INFORMATION:",
            f"Name: {contact.get('name','')}",
            f"Location: {contact.get('location','')}",
            f"Email: {contact.get('email','')}",
            f"Phone: {contact.get('phone','')}",
            "",
            "JOB DETAILS:",
            f"Company: {job_listing.company}",
            f"Role: {job_listing.job_title}",
            f"Job Description URL: {job_listing.url or 'N/A'}",
            "",
            "TARGET KEYWORDS:",
            _summarize_keyword_details(keywords, keyword_details),
            "",
            "JOB DESCRIPTION:",
            job_listing.description,
            "",
            "PRIMARY RESUME MARKDOWN:",
            resume_assets_text,
            "",
            "SUPPORTING DOCUMENTS:",
            _format_supporting_docs(supporting_docs),
            "",
            "Produce the final resume as a .docx file and return it as instructed.",
        ]
    )

    messages: List[Dict[str, str]] = [{"role": "system", "content": BASE_SYSTEM_PROMPT}]
    if prompt_spec:
        messages.append({"role": "system", "content": f"Resume and cover letter guidelines:\n{prompt_spec}"})
    messages.append({"role": "user", "content": user_prompt})

    docx_bytes = _request_docx(messages)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(docx_bytes)


def create_cover_letter_docx(
    output_path: Path,
    resume_assets_text: str,
    job_listing: JobListing,
    keywords: List[str],
    contact_override: Optional[Dict[str, str]] = None,
    keyword_details: Optional[List[Dict[str, Any]]] = None,
) -> None:
    contact = contact_override or parse_contact_block(resume_assets_text)
    prompt_spec = _load_prompt_spec()

    user_prompt = "\n".join(
        [
            "Create a tailored cover letter using the provided data.",
            "",
            "CONTACT INFORMATION:",
            f"Name: {contact.get('name','')}",
            f"Location: {contact.get('location','')}",
            f"Email: {contact.get('email','')}",
            f"Phone: {contact.get('phone','')}",
            "",
            "JOB DETAILS:",
            f"Company: {job_listing.company}",
            f"Role: {job_listing.job_title}",
            f"Job Description URL: {job_listing.url or 'N/A'}",
            "",
            "TARGET KEYWORDS:",
            _summarize_keyword_details(keywords, keyword_details),
            "",
            "JOB DESCRIPTION:",
            job_listing.description,
            "",
            "PRIMARY RESUME MARKDOWN:",
            resume_assets_text,
            "",
            "Create a cover letter highlighting the strongest matches,"
            " and return the final .docx file as Base64 per instructions.",
        ]
    )

    messages: List[Dict[str, str]] = [{"role": "system", "content": BASE_SYSTEM_PROMPT}]
    if prompt_spec:
        messages.append({"role": "system", "content": f"Resume and cover letter guidelines:\n{prompt_spec}"})
    messages.append({"role": "user", "content": user_prompt})

    docx_bytes = _request_docx(messages)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(docx_bytes)
