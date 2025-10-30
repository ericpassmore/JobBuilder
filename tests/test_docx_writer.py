from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from jobbuilder import docx_writer
from jobbuilder.job_ingest import JobListing


@pytest.fixture(name="resume_text")
def _resume_text() -> str:
    base_resume = Path(__file__).resolve().parents[1] / "BaseResume" / "EricPassmoreShortForm.md"
    return base_resume.read_text(encoding="utf-8")


def test_cover_letter_fallback_generates_structured_docx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, resume_text: str) -> None:
    """Ensure we produce a real DOCX with structured content when the OpenAI response is unusable."""

    output_path = tmp_path / "DualEntry_cover_letter.docx"

    job = JobListing(
        company="DualEntry",
        job_title="Senior/Staff Backend Engineer",
        description="We need technology leadership, scalability, and product execution experience.",
        url=None,
        source="test",
    )

    monkeypatch.setattr(docx_writer, "_request_docx", lambda messages: b"plain text response")

    docx_writer.create_cover_letter_docx(
        output_path=output_path,
        resume_assets_text=resume_text,
        job_listing=job,
        keywords=["technology", "scalability", "product execution"],
        keyword_details=[],
    )

    assert output_path.exists()
    assert zipfile.is_zipfile(output_path)

    with zipfile.ZipFile(output_path, "r") as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")

    assert "DualEntry" in document_xml
    assert "Senior/Staff Backend Engineer" in document_xml
    assert "How my background supports DualEntry" in document_xml
    assert "<w:b" in document_xml  # ensures we generated bold requirement labels
