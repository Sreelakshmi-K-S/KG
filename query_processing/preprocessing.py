from __future__ import annotations

import re
import unicodedata


class QueryPreprocessor:
    """Conservative preprocessing for short biomedical questions.

    Preserve case and biomedical punctuation in the normalized text because gene
    symbols and variants may be case-sensitive (e.g., p53, BRCA1, c.68_69delAG).
    The original input is always retained separately.
    """

    _whitespace = re.compile(r"\s+")

    def normalize(self, text: str) -> str:
        if not isinstance(text, str):
            raise TypeError("Question must be a string.")
        normalized = unicodedata.normalize("NFKC", text)
        normalized = normalized.replace("\u00a0", " ")
        normalized = self._whitespace.sub(" ", normalized).strip()
        return normalized

    def validate(self, text: str, max_chars: int = 4000) -> None:
        if not isinstance(text, str):
            raise TypeError("Question must be a string.")
        if not text.strip():
            raise ValueError("Question cannot be empty.")
        if len(text) > max_chars:
            raise ValueError(f"Question exceeds the {max_chars}-character limit.")
