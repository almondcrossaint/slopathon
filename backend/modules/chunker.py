import re

KNOWN_HEADINGS = [
    "Business Overview",
    "Risk Factors",
    "Management Discussion and Analysis",
    "Financial Highlights",
]


def chunk_by_headings(text: str) -> list[dict]:
    """
    Split text into sections by detecting known headings (case-insensitive).
    Returns list of { "heading": str, "content": str }.
    Falls back to [{ "heading": "Full Report", "content": text }] if no headings found.
    """
    # Build a pattern that matches any known heading (case-insensitive)
    pattern = re.compile(
        r"(" + "|".join(re.escape(h) for h in KNOWN_HEADINGS) + r")",
        re.IGNORECASE,
    )

    matches = list(pattern.finditer(text))

    if not matches:
        return [{"heading": "Full Report", "content": text}]

    chunks = []
    for i, match in enumerate(matches):
        # Use canonical casing from KNOWN_HEADINGS
        canonical = next(
            h for h in KNOWN_HEADINGS if h.lower() == match.group(0).lower()
        )
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        chunks.append({"heading": canonical, "content": content})

    return chunks
