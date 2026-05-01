from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o").strip() or "gpt-4o"

    max_search_rounds: int = 2
    max_queries_per_round: int = 4
    max_web_docs: int = 3
    max_pdf_docs: int = 2
    max_pdf_pages: int = 15

    output_dir: Path = Path("outputs")
