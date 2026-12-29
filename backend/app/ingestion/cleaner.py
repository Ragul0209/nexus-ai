"""Tidy text taken from PDF and DOCX files.

Do not use this on TXT, Markdown or Python files: their spaces and line breaks
have meaning, and changing them would make line numbers wrong.
"""

import re

REPLACEMENTS = str.maketrans(
    {
        # PDFs often store these letter pairs as one symbol, which would stop
        # a search for "configuration" from matching.
        "ﬀ": "ff",
        "ﬁ": "fi",
        "ﬂ": "fl",
        "ﬃ": "ffi",
        "ﬄ": "ffl",
        "\u00a0": " ",  # non-breaking space
        "\u00ad": None,  # invisible hyphen
        "\u200b": None,  # invisible space
    }
)


def clean_extracted_text(text: str) -> str:
    text = text.translate(REPLACEMENTS)
    text = re.sub(r"[ \t]+", " ", text)  # several spaces -> one
    text = re.sub(r" ?\n ?", "\n", text)  # no spaces around line breaks
    text = re.sub(r"\n{3,}", "\n\n", text)  # several blank lines -> one
    return text.strip()
