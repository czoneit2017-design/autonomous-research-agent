from __future__ import annotations

import os
import re
import tempfile
from dataclasses import asdict, dataclass
from typing import List, Optional

import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    is_pdf: bool

    def to_dict(self) -> dict:
        return asdict(self)


def looks_like_pdf(url: str) -> bool:
    lowered = url.lower()
    return lowered.endswith(".pdf") or ".pdf?" in lowered or "pdf" in lowered.split("/")[-1]


def search_web(query: str, max_results: int = 8) -> List[SearchResult]:
    results: List[SearchResult] = []
    with DDGS() as ddgs:
        raw_results = ddgs.text(query, max_results=max_results)
        for item in raw_results:
            url = item.get("href") or item.get("url") or ""
            title = item.get("title") or ""
            snippet = item.get("body") or item.get("snippet") or ""
            if not url:
                continue
            results.append(
                SearchResult(
                    title=title.strip(),
                    url=url.strip(),
                    snippet=snippet.strip(),
                    is_pdf=looks_like_pdf(url),
                )
            )
    return results


def fetch_webpage_text(url: str, timeout: int = 20, max_chars: int = 6000) -> str:
    headers = {"User-Agent": USER_AGENT}
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{2,}", "\n\n", text).strip()
    return text[:max_chars]


def download_pdf(url: str, timeout: int = 30) -> Optional[str]:
    headers = {"User-Agent": USER_AGENT}
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()

    content_type = response.headers.get("Content-Type", "").lower()
    if "pdf" not in content_type and not looks_like_pdf(url):
        return None

    tmp_dir = tempfile.mkdtemp(prefix="research_agent_")
    file_path = os.path.join(tmp_dir, "document.pdf")
    with open(file_path, "wb") as f:
        f.write(response.content)
    return file_path
