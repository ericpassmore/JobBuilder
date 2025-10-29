from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from jobbuilder.docx_writer import _summarize_keyword_details
from jobbuilder.keywords import extract_keywords_pro


def test_extract_keywords_pro_prioritises_contextual_terms() -> None:
    text = """
    Requirements
    - Hands-on experience building APIs with Python 3.11 and FastAPI in production.
    - You must demonstrate leadership across cross-functional teams.

    About You
    - You bring a product-led growth mindset and strong communication skills.

    Preferred
    - Familiarity with Terraform (optional).
    """

    keywords = extract_keywords_pro(text, max_keywords=12)

    python_entry = next((item for item in keywords if "python 3.11" in item["term"].lower()), None)
    assert python_entry is not None
    assert python_entry["type"] == "tech"
    assert python_entry["evidence"], "Expected evidence for Python 3.11 keyword"

    product_entry = next((item for item in keywords if "product-led growth" in item["term"].lower()), None)
    assert product_entry is not None
    assert product_entry["type"] == "soft"


def test_keyword_summary_adds_contextual_bullets() -> None:
    terms = ["Python 3.11", "Product-led growth mindset"]
    details = [
        {
            "term": "Python 3.11",
            "type": "tech",
            "score": 4.2,
            "evidence": [{"section": "requirements", "sentence": "Must have experience with Python 3.11 for API development."}],
            "variants": ["Python 3.11"],
        },
        {
            "term": "Product-led growth mindset",
            "type": "soft",
            "score": 2.3,
            "evidence": [{"section": "about you", "sentence": "Bring a product-led growth mindset to collaborate with product teams."}],
            "variants": ["Product-led growth mindset", "product-led growth mindset"],
        },
    ]

    summary = _summarize_keyword_details(terms, details, max_items=2)

    lines = summary.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("- Python 3.11")
    assert "requirements" in lines[0].lower()
    assert "product-led growth mindset" in lines[1].lower()
