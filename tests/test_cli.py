from __future__ import annotations

import csv
import sys
import textwrap
from pathlib import Path
from typing import Any, Dict, List

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from jobbuilder import cli  # noqa: E402  # pylint: disable=wrong-import-position
import jobbuilder.generator as generator  # noqa: E402  # pylint: disable=wrong-import-position


DISNEY_ANDROID_DESCRIPTION = textwrap.dedent(
    """
    Full job description
    Disney Entertainment and ESPN Product & Technology

    Technology is at the heart of Disney’s past, present, and future. Disney Entertainment and ESPN Product & Technology is a global organization of engineers, product developers, designers, technologists, data scientists, and more – all working to build and advance the technological backbone for Disney’s media business globally. The team marries technology with creativity to build world-class products, enhance storytelling, and drive velocity, innovation, and scalability for our businesses. We are Storytellers and Innovators. Creators and Builders. Entertainers and Engineers. We work with every part of The Walt Disney Company’s media portfolio to advance the technological foundation and consumer media touch points serving millions of people around the world. We are specifically part of Product Engineering. This is a unified team responsible for the engineering of Disney Entertainment & ESPN digital and streaming products and platforms. This includes product engineering, media engineering, quality assurance, engineering behind personalization, commerce, lifecycle, and identity.

    Here are a few reasons why we think you’d love working here:

    1. Building the future of Disney’s media: Our Technologists are designing and building the products and platforms that will power our media, advertising, and distribution businesses for years to come.

    2. Reach, Scale & Impact: More than ever, Disney’s technology and products serve as a signature doorway for fans' connections with the company’s brands and stories. Disney+. Hulu. ESPN. ABC. ABC News…and many more. These products and brands – and the unmatched stories, storytellers, and events they carry – matter to millions of people globally.

    3. Innovation: We develop and implement groundbreaking products and techniques that shape industry norms and solve complex and distinctive technical problems.

    Disney’s Android team is seeking a Software Engineer who is excited to build apps enjoyed by millions around the world. You will be building scalable, elegant solutions for the Disney+ Android application across a wide array of devices including phones, tablets, and TVs. Our highly collaborative group works in tandem with many cross-functional teams. We value pristine communication skills, both written and verbal, as well as a bias for action. We are incredibly invested in maintaining high code quality standards with unit tests, automated tests, modern libraries, and a Kotlin codebase. We strive to build the best Live and video-on-demand (VOD) applications in the world, and we look forward to hearing more about your skills and how they can help us achieve this lofty goal.

    Responsibilities:
    As an Android Engineer working for Disney, you are comfortable with the Android SDK and are ready to own entire features.
    You have a solid foundation of skills including debugging skills, familiarity with Android Studio, and how to maximize it.
    You are prepared to dive into moderately complex issues such as memory leaks and lifecycle issues.
    You understand the value of being organized, planning ahead, and accompanying features and fixes with tests and documentation.
    You are eager for constructive feedback from mentors and are willing to collaborate with less experienced engineers all the same.
    Basic Qualification:
    3 years of relevant work experience
    Bachelor’s degree in computer science or a closely related one.
    Proven experience developing native Android apps
    Familiarity with the Android SDK, Activity and Fragment lifecycles, threading, custom views, and animations
    Familiarity with common object-oriented programming patterns and experience with when to leverage them
    Proficiency with Kotlin, Android Studio, Gradle, etc.
    Be independent, hardworking, and capable of working towards results across teams
    Be an excellent communicator who collaborates well across teams


    Preferred Qualification:
    Experience with Scrum and Agile methodologies
    Experience with test automation, dependency injection frameworks, and continuous integration
    In-depth knowledge of web-service and data-driven application architecture
    Experience with streaming video, codecs, and DRM
    """
).strip()


def test_cli_generates_artifacts_for_disney_android_role(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    resume_calls: List[Dict[str, Any]] = []
    cover_calls: List[Dict[str, Any]] = []

    def fake_resume_docx(
        *,
        output_path: Path,
        resume_assets_text: str,  # noqa: ARG001
        supporting_docs: Dict[str, str],  # noqa: ARG001
        job_listing,  # type: ignore[no-untyped-def]
        keywords: List[str],
        keyword_details: List[Dict[str, Any]],  # noqa: ARG001
    ) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("resume docx placeholder", encoding="utf-8")
        resume_calls.append({"output_path": output_path, "job_listing": job_listing, "keywords": keywords})

    def fake_cover_letter_docx(
        *,
        output_path: Path,
        resume_assets_text: str,  # noqa: ARG001
        job_listing,  # type: ignore[no-untyped-def]
        keywords: List[str],
        contact_override=None,  # noqa: ARG001
        keyword_details: List[Dict[str, Any]],  # noqa: ARG001
    ) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("cover letter docx placeholder", encoding="utf-8")
        cover_calls.append({"output_path": output_path, "job_listing": job_listing, "keywords": keywords})

    monkeypatch.setattr(generator, "create_resume_docx", fake_resume_docx)
    monkeypatch.setattr(generator, "create_cover_letter_docx", fake_cover_letter_docx)

    base_resume_dir = Path(__file__).resolve().parents[1] / "BaseResume"
    output_dir = tmp_path / "CustomResume"
    tracker_path = tmp_path / "Tracker.csv"

    monkeypatch.setattr(cli, "_prompt_for_description", lambda: DISNEY_ANDROID_DESCRIPTION)

    exit_code = cli.main(
        [
            "--company",
            "Disney",
            "--job-title",
            "Software Engineer II- Android",
            "--output-dir",
            str(output_dir),
            "--tracker",
            str(tracker_path),
            "--base-resume-dir",
            str(base_resume_dir),
        ]
    )

    assert exit_code == 0
    assert resume_calls, "Resume generation should have been triggered"
    assert cover_calls, "Cover letter generation should have been triggered"

    resume_path = resume_calls[0]["output_path"]
    cover_path = cover_calls[0]["output_path"]

    assert resume_path.name == "Disney_Software_Engineer_II_Android_user_provided.docx"
    assert cover_path.name == "Disney_Software_Engineer_II_Android_user_provided_cover_letter.docx"
    assert resume_path.exists()
    assert cover_path.exists()

    tracker_rows = list(csv.DictReader(tracker_path.open(encoding="utf-8")))
    assert tracker_rows, "Tracker should contain at least one row"
    tracker_row = tracker_rows[0]
    assert tracker_row["Company Name"] == "Disney"
    assert tracker_row["Job Title"] == "Software Engineer II- Android"
    assert tracker_row["URL Hash"] == "user_provided"

    keywords_seen = resume_calls[0]["keywords"]
    assert any("android" in term.lower() for term in keywords_seen), "Expected Android keyword to be extracted"

    captured = capsys.readouterr().out
    assert "Generated resume:" in captured
    assert "Generated cover letter:" in captured
    assert "Top keywords:" in captured


def test_cli_debug_openai_prints_messages(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base_resume_dir = Path(__file__).resolve().parents[1] / "BaseResume"
    output_dir = tmp_path / "CustomResume"
    tracker_path = tmp_path / "Tracker.csv"

    monkeypatch.setattr(cli, "_prompt_for_description", lambda: DISNEY_ANDROID_DESCRIPTION)

    exit_code = cli.main(
        [
            "--company",
            "Disney",
            "--job-title",
            "Software Engineer II- Android",
            "--output-dir",
            str(output_dir),
            "--tracker",
            str(tracker_path),
            "--base-resume-dir",
            str(base_resume_dir),
            "--debug-openai",
        ]
    )

    assert exit_code == 0
    captured = capsys.readouterr().out
    assert "OPENAI DEBUG (RESUME)" in captured
    assert "OPENAI DEBUG (COVER LETTER)" in captured
    assert not output_dir.exists(), "Debug mode should not create output files"
