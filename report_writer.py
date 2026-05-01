from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List


def build_evidence_block(evidence_items: List[Dict]) -> str:
    lines: List[str] = []
    for idx, item in enumerate(evidence_items, start=1):
        lines.append(f"Evidence {idx}")
        lines.append(f"Type: {item.get('type', 'unknown')}")
        lines.append(f"Title: {item.get('title', 'Untitled')}")
        lines.append(f"URL: {item.get('url', 'N/A')}")
        lines.append("Content:")
        lines.append(item.get("content", "")[:5000])
        lines.append("-" * 70)
    return "\n".join(lines)


def slugify(value: str) -> str:
    value = value.strip().lower()
    safe = []
    for ch in value:
        if ch.isalnum():
            safe.append(ch)
        elif ch in (" ", "-", "_"):
            safe.append("-")
    slug = "".join(safe)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "report"


def save_report(topic: str, report_text: str, output_dir: Path) -> Dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"{timestamp}_{slugify(topic)[:60]}"

    md_path = output_dir / f"{base_name}.md"
    txt_path = output_dir / f"{base_name}.txt"

    md_path.write_text(report_text, encoding="utf-8")
    txt_path.write_text(report_text, encoding="utf-8")

    return {
        "markdown": str(md_path),
        "text": str(txt_path),
    }
