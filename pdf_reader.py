from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from pypdf import PdfReader


def clean_text(text: str) -> str:
    if not text:
        return ""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines)


def extract_pdf_text(pdf_path: str | Path, max_pages: int = 20) -> Dict[str, Any]:
    pdf_path = Path(pdf_path)
    reader = PdfReader(str(pdf_path))
    page_texts: List[str] = []
    pages_to_read = min(len(reader.pages), max_pages)

    for i in range(pages_to_read):
        text = reader.pages[i].extract_text() or ""
        page_texts.append(clean_text(text))

    full_text = "\n\n".join(page_texts).strip()
    return {
        "path": str(pdf_path),
        "pages_read": pages_to_read,
        "text": full_text,
        "page_texts": page_texts,
    }


def is_text_useful(text: str, min_chars: int = 300) -> bool:
    return len((text or "").strip()) >= min_chars
