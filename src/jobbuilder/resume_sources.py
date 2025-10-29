"""Helpers for loading existing resume content stored as markdown."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


@dataclass
class ResumeAssets:
    """Container with resume markdown snippets."""

    primary_resume: str
    supporting_docs: Dict[str, str]


def load_resume_assets(base_dir: Path | str = Path("BaseResume")) -> ResumeAssets:
    """Load markdown resume snippets from the provided directory."""

    base_path = Path(base_dir)
    if not base_path.exists():
        raise FileNotFoundError(f"Resume base directory not found: {base_path}")

    markdown_files: List[Path] = sorted(base_path.glob("*.md"))
    if not markdown_files:
        raise FileNotFoundError(f"No markdown resume sources found in {base_path}")

    primary_file = None
    supporting: Dict[str, str] = {}

    for md_file in markdown_files:
        text = md_file.read_text(encoding="utf-8")
        if md_file.name.lower().startswith("ericpassmoreshortform"):
            primary_file = text
        else:
            supporting[md_file.name] = text

    if primary_file is None:
        primary_file = markdown_files[0].read_text(encoding="utf-8")

    return ResumeAssets(primary_resume=primary_file, supporting_docs=supporting)


def parse_contact_block(primary_resume_markdown: str) -> Dict[str, str]:
    """Extract name and contact details from the leading lines of the markdown resume."""

    lines = [line.strip() for line in primary_resume_markdown.splitlines() if line.strip()]

    contact: Dict[str, str] = {"name": "", "location": "", "email": "", "phone": ""}

    if not lines:
        return contact

    # Expect first non-empty line to be the main heading
    contact["name"] = lines[0].lstrip("# ").strip()

    for line in lines[1:5]:
        if "@" in line and " " in line:
            parts = [part.strip() for part in line.split("|")]
            if len(parts) >= 3:
                contact["location"], contact["phone"], contact["email"] = parts[:3]
            else:
                for part in parts:
                    part_lower = part.lower()
                    if "@" in part_lower:
                        contact["email"] = part
                    elif part_lower.replace(" ", "").replace("(", "").replace(")", "").isdigit():
                        contact["phone"] = part
                    else:
                        contact["location"] = part
            break

    return contact
