from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

LOGGER = logging.getLogger(__name__)


class FilingParser:
    def html_to_text(self, html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")

        for tag in soup(["script", "style", "noscript", "svg", "img", "meta", "link"]):
            tag.decompose()

        text = soup.get_text(separator="\n")
        cleaned = self._normalize_whitespace(text)
        LOGGER.info("Parsed filing HTML into %s characters of clean text", len(cleaned))
        return cleaned

    def limit_text(self, text: str, max_chars: int) -> str:
        if len(text) <= max_chars:
            return text
        LOGGER.info("Trimming filing text from %s to %s characters", len(text), max_chars)
        return text[:max_chars]

    @staticmethod
    def _normalize_whitespace(text: str) -> str:
        lines = [line.strip() for line in text.splitlines()]
        non_empty = [line for line in lines if line]
        collapsed = "\n".join(non_empty)
        collapsed = re.sub(r"\n{3,}", "\n\n", collapsed)
        collapsed = re.sub(r"[ \t]{2,}", " ", collapsed)
        return collapsed.strip()

