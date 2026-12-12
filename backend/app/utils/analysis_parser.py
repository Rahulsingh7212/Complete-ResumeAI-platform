# app/utils/analysis_parser.py

import re
import logging

logger = logging.getLogger(__name__)


def parse_score_from_text(text: str) -> int | None:
    """Extract the score number from the analysis text."""
    match = re.search(r"### SCORE:\s*(\d{1,3})", text)
    if match:
        score = int(match.group(1))
        return min(max(score, 0), 100)  # Clamp 0-100
    return None


def parse_sections(text: str) -> dict:
    """Parse the analysis text into named sections."""
    section_names = [
        "STRENGTHS",
        "WEAKNESSES",
        "KEYWORD MATCH",
        "SUGGESTIONS",
        "SKILLS GAP",
        "FORMATTING TIPS",
        "SUMMARY",
    ]

    sections = {}

    for i, name in enumerate(section_names):
        # Match from "### NAME" to the next "### " or end of text
        pattern = rf"### {re.escape(name)}\s*\n([\s\S]*?)(?=### |$)"
        match = re.search(pattern, text)
        if match:
            sections[name] = match.group(1).strip()

    return sections


def get_score_color(score: int) -> str:
    """Return a color label based on score."""
    if score >= 81:
        return "excellent"
    elif score >= 61:
        return "good"
    elif score >= 41:
        return "fair"
    return "poor"


# ───────── NEW: KEYWORD GAP PARSER ─────────

def parse_keyword_gap(sections: dict) -> dict | None:
    """
    Parse the KEYWORD MATCH section into structured keyword data.
    Extracts matched keywords, missing keywords, and match percentage.
    """
    keyword_text = sections.get("KEYWORD MATCH", "")
    if not keyword_text:
        return None

    matched = []
    missing = []
    match_percentage = None

    # Try to extract match percentage
    percentage_patterns = [
        r"(?:match|alignment|fit)\s*(?:percentage|rate|score)?[:\s]*(\d{1,3})%",
        r"(\d{1,3})%\s*(?:match|alignment|fit)",
        r"(\d{1,3})%",
    ]

    for pattern in percentage_patterns:
        match = re.search(pattern, keyword_text, re.IGNORECASE)
        if match:
            match_percentage = min(int(match.group(1)), 100)
            break

    # Model output can contain either a bullet list or comma-separated keywords.
    heading = re.compile(
        r"^(?:jd\s+)?(?:keywords?\s+(?:that\s+(?:are\s+)?)?)?"
        r"(?P<label>not found|not present|missing|absent|matched|matching|present|found|appear)"
        r"\b[^:]*?(?::\s*(?P<items>.*)|$)", re.IGNORECASE
    )
    current = None
    for line in keyword_text.splitlines():
        clean = re.sub(r"^\s*(?:[-•*]\s+|\d+[.)]\s+)", "", line).strip()
        clean = clean.replace("**", "").replace("`", "").lstrip("# ").strip()
        if not clean:
            continue
        marker = clean[:1]
        label = heading.match(clean.lstrip("✅❌ ").strip())
        if label or marker in {"✅", "❌"}:
            negative = label and label["label"].lower() in {"missing", "absent", "not present", "not found"}
            current = missing if negative or marker == "❌" else matched
            items = (label["items"] or "") if label else clean[1:].strip()
        elif re.search(r"\b(?:percentage|recommendations?|alignment|match score)\b|\d+%", clean, re.I):
            current = None
            continue
        elif current is not None and re.match(r"\s*(?:[-•*]\s+|\d+[.)]\s+)", line):
            items = clean
        else:
            current = None
            continue
        current.extend(item.strip() for item in items.split(",") if 0 < len(item.strip()) < 100)

    # Deduplicate
    matched = list(dict.fromkeys(matched))[:20]
    missing = list(dict.fromkeys(missing))[:20]

    return {
        "matched": matched,
        "missing": missing,
        "match_percentage": match_percentage,
        "raw_text": keyword_text,
    }