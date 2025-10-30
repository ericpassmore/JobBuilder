"""Generate DOCX files via OpenAI chat completions."""

from __future__ import annotations

import base64
import binascii
import io
import os
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, cast

from dotenv import load_dotenv
from openai import OpenAI
from openai.types.chat import (
    ChatCompletionMessageParam,
    ChatCompletionSystemMessageParam,
    ChatCompletionUserMessageParam,
)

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

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="xml" ContentType="application/xml"/>
    <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""

PACKAGE_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

DOCUMENT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>
"""


@dataclass
class ParagraphRun:
    """Simple representation of a DOCX run."""

    text: str
    bold: bool = False


@dataclass
class ParagraphSpec:
    """A paragraph composed of runs."""

    runs: Sequence[ParagraphRun]


def _print_debug_messages(
    doc_type: str, output_path: Path, messages: Sequence[ChatCompletionMessageParam]
) -> None:
    divider = "=" * 72
    print(divider)
    print(f"OPENAI DEBUG ({doc_type.upper()}) → {output_path}")
    print(divider)
    for idx, message in enumerate(messages, start=1):
        message_dict = cast(Dict[str, Any], message)
        role = cast(str, message_dict.get("role", ""))
        content_value = message_dict.get("content", "")
        content = content_value if isinstance(content_value, str) else str(content_value)
        print(f"[{idx}] role={role}")
        print(content)
        print("-" * 40)
    print(divider)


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
    except binascii.Error as exc:
        raise ValueError("Failed to decode DOCX Base64 payload.") from exc


def _request_docx(messages: Sequence[ChatCompletionMessageParam]) -> bytes:
    client = _get_openai_client()
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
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


def _build_messages(user_prompt: str, prompt_spec: str) -> List[ChatCompletionMessageParam]:
    system_prompt: ChatCompletionSystemMessageParam = {
        "role": "system",
        "content": BASE_SYSTEM_PROMPT,
    }
    messages: List[ChatCompletionMessageParam] = [system_prompt]
    if prompt_spec:
        guidelines_message: ChatCompletionSystemMessageParam = {
            "role": "system",
            "content": f"Resume and cover letter guidelines:\n{prompt_spec}",
        }
        messages.append(guidelines_message)
    user_message: ChatCompletionUserMessageParam = {
        "role": "user",
        "content": user_prompt,
    }
    messages.append(user_message)
    return messages


def _compose_resume_user_prompt(
    contact: Dict[str, str],
    job_listing: JobListing,
    resume_assets_text: str,
    supporting_docs: Dict[str, str],
    keywords: List[str],
    keyword_details: Optional[List[Dict[str, Any]]],
) -> str:
    return "\n".join(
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


def _compose_cover_letter_user_prompt(
    contact: Dict[str, str],
    job_listing: JobListing,
    resume_assets_text: str,
    keywords: List[str],
    keyword_details: Optional[List[Dict[str, Any]]],
) -> str:
    return "\n".join(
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


def _looks_like_docx(data: bytes) -> bool:
    if not data or len(data) < 4:
        return False
    if not data.startswith(b"PK"):
        return False
    return zipfile.is_zipfile(io.BytesIO(data))


def _collect_resume_accomplishments(resume_markdown: str) -> List[str]:
    bullets = []
    bullet_pattern = re.compile(r"^\s*[-*]\s+(.*)")
    for line in resume_markdown.splitlines():
        match = bullet_pattern.match(line)
        if match:
            text = match.group(1).strip()
            if text:
                bullets.append(text)
    # Include sentences from summary if bullet coverage is light.
    if len(bullets) < 5:
        summary_pattern = re.compile(r"^\s*[A-Z].*?\.$")
        for line in resume_markdown.splitlines():
            stripped = line.strip()
            if summary_pattern.match(stripped):
                bullets.append(stripped)
    return bullets


def _ensure_sentence(text: str) -> str:
    clean = text.strip()
    if not clean:
        return ""
    if clean[-1] not in ".!?":
        clean += "."
    return clean


def _format_keyword_label(keyword: str | None) -> str:
    if not keyword:
        return "Impact"
    clean = keyword.strip()
    if not clean:
        return "Impact"
    if clean.isupper():
        return clean.title()
    if clean.islower():
        return clean.title()
    return clean


def _select_highlight_accomplishment(accomplishments: List[str]) -> str:
    if not accomplishments:
        return ""
    for item in accomplishments:
        if any(char.isdigit() for char in item):
            return item
    return accomplishments[0]


def _build_requirement_mappings(
    keywords: List[str],
    accomplishments: List[str],
    max_items: int = 3,
) -> List[Tuple[str, str]]:
    if not accomplishments:
        accomplishments = [
            "Built and led global engineering teams delivering large-scale media and commerce platforms",
            "Directed blockchain wallet and consensus initiatives that reduced finality time from 126s to 1s",
            "Created subscription infrastructure supporting $80B+ annual revenue while improving customer experience",
        ]

    used_indexes: set[int] = set()
    results: List[Tuple[str, str]] = []

    def claim_accomplishment(term: Optional[str]) -> str:
        target = term or ""
        target_lower = target.lower()
        # Prefer accomplishment containing the keyword.
        for idx, item in enumerate(accomplishments):
            if idx in used_indexes:
                continue
            if target_lower and target_lower in item.lower():
                used_indexes.add(idx)
                return item
        # Otherwise grab the next unused accomplishment.
        for idx, item in enumerate(accomplishments):
            if idx in used_indexes:
                continue
            used_indexes.add(idx)
            return item
        # Fallback to the first entry.
        return accomplishments[0]

    terms = keywords[:max_items] or ["Engineering Leadership", "Scalable Systems", "Customer Experience"]
    for term in terms:
        label = _format_keyword_label(term)
        achievement = claim_accomplishment(term)
        results.append((label, _ensure_sentence(achievement)))

    return results[:max_items]


def _build_basic_docx(paragraphs: Sequence[ParagraphSpec]) -> bytes:
    body_parts: List[str] = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:v="urn:schemas-microsoft-com:vml" '
        'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:w10="urn:schemas-microsoft-com:office:word" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
        'xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk" '
        'xmlns:wne="http://schemas.microsoft.com/office/word/2006/wordml" '
        'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
        'mc:Ignorable="w14 wp14"><w:body>',
    ]

    for paragraph in paragraphs:
        body_parts.append("<w:p>")
        if not paragraph.runs:
            body_parts.append("<w:r><w:t/></w:r>")
        else:
            for run in paragraph.runs:
                safe_text = run.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                body_parts.append("<w:r>")
                if run.bold:
                    body_parts.append("<w:rPr><w:b/></w:rPr>")
                body_parts.append(f'<w:t xml:space="preserve">{safe_text}</w:t>')
                body_parts.append("</w:r>")
        body_parts.append("</w:p>")

    body_parts.append(
        "<w:sectPr>"
        '<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720" w:header="720" w:footer="720" w:gutter="0"/>'
        "</w:sectPr>"
    )
    body_parts.append("</w:body></w:document>")

    document_xml = "".join(body_parts).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        archive.writestr("_rels/.rels", PACKAGE_RELS_XML)
        archive.writestr("word/_rels/document.xml.rels", DOCUMENT_RELS_XML)
        archive.writestr("word/document.xml", document_xml)
    return buffer.getvalue()


def _compose_cover_letter_paragraphs(
    contact: Dict[str, str],
    job_listing: JobListing,
    keywords: List[str],
    resume_assets_text: str,
) -> Sequence[ParagraphSpec]:
    company = (job_listing.company or "your team").strip()
    role = (job_listing.job_title or "the role").strip()
    contact_name = (contact.get("name") or "").strip()
    email = (contact.get("email") or "").strip()
    phone = (contact.get("phone") or "").strip()
    contact_line = " | ".join(part for part in [email, phone] if part)

    accomplishments = _collect_resume_accomplishments(resume_assets_text)
    highlight = _select_highlight_accomplishment(accomplishments)

    opening_sentence = (
        f"I’m excited to apply for the {role} position at {company}. "
        + (
            f"A recent highlight: {_ensure_sentence(highlight)} "
            if highlight
            else "I bring a track record of scaling engineering organizations and shipping secure, resilient platforms. "
        )
        + f"I would be thrilled to bring that momentum to {company}."
    )

    mappings = _build_requirement_mappings(keywords, accomplishments)

    paragraphs: List[ParagraphSpec] = [
        ParagraphSpec(runs=[ParagraphRun(text=f"Dear Hiring Team at {company},")]),
        ParagraphSpec(runs=[ParagraphRun(text=opening_sentence)]),
        ParagraphSpec(runs=[ParagraphRun(text=f"How my background supports {company}:")]),
    ]

    for label, achievement in mappings:
        paragraphs.append(
            ParagraphSpec(
                runs=[
                    ParagraphRun(text=f"{label}: ", bold=True),
                    ParagraphRun(text=achievement),
                ]
            )
        )

    closing_sentence = (
        f"I would welcome the chance to discuss how my experience can accelerate {company}'s priorities. "
        "Please let me know a convenient time to connect."
    )
    paragraphs.append(ParagraphSpec(runs=[ParagraphRun(text=closing_sentence)]))
    paragraphs.append(ParagraphSpec(runs=[ParagraphRun(text="Thank you for your consideration.")]))
    paragraphs.append(ParagraphSpec(runs=[ParagraphRun(text="Sincerely,")]))
    if contact_name:
        paragraphs.append(ParagraphSpec(runs=[ParagraphRun(text=contact_name)]))
    if contact_line:
        paragraphs.append(ParagraphSpec(runs=[ParagraphRun(text=contact_line)]))

    return paragraphs


def _generate_fallback_cover_letter_docx(
    contact: Dict[str, str],
    job_listing: JobListing,
    keywords: List[str],
    resume_assets_text: str,
) -> bytes:
    paragraphs = _compose_cover_letter_paragraphs(contact, job_listing, keywords, resume_assets_text)
    return _build_basic_docx(paragraphs)


def create_resume_docx(
    output_path: Path,
    resume_assets_text: str,
    supporting_docs: Dict[str, str],
    job_listing: JobListing,
    keywords: List[str],
    keyword_details: Optional[List[Dict[str, Any]]] = None,
    debug_mode: bool = False,
) -> None:
    contact = parse_contact_block(resume_assets_text)
    prompt_spec = _load_prompt_spec()

    user_prompt = _compose_resume_user_prompt(
        contact=contact,
        job_listing=job_listing,
        resume_assets_text=resume_assets_text,
        supporting_docs=supporting_docs,
        keywords=keywords,
        keyword_details=keyword_details,
    )
    messages = _build_messages(user_prompt, prompt_spec)

    if debug_mode:
        _print_debug_messages("resume", output_path, messages)
        return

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
    debug_mode: bool = False,
) -> None:
    contact = contact_override or parse_contact_block(resume_assets_text)
    prompt_spec = _load_prompt_spec()

    user_prompt = _compose_cover_letter_user_prompt(
        contact=contact,
        job_listing=job_listing,
        resume_assets_text=resume_assets_text,
        keywords=keywords,
        keyword_details=keyword_details,
    )
    messages = _build_messages(user_prompt, prompt_spec)

    if debug_mode:
        _print_debug_messages("cover letter", output_path, messages)
        return

    try:
        docx_bytes = _request_docx(messages)
    except Exception:  # pragma: no cover - network/auth failures fall back to template
        docx_bytes = b""

    if not _looks_like_docx(docx_bytes):
        docx_bytes = _generate_fallback_cover_letter_docx(contact, job_listing, keywords, resume_assets_text)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(docx_bytes)
