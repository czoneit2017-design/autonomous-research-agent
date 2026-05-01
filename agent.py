from __future__ import annotations

import json
from typing import Any, Dict, List

from openai import OpenAI, RateLimitError

from config import Settings
from pdf_reader import extract_pdf_text, is_text_useful
from prompts import PLANNER_PROMPT, REFLECTION_PROMPT, REPORT_PROMPT
from report_writer import build_evidence_block, save_report
from tools import download_pdf, fetch_webpage_text, search_web


class ResearchAgent:
    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not set.")

        self.settings = settings
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def _llm_json(self, instructions: str, user_input: str) -> Dict[str, Any]:
        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=instructions,
                input=f"Return ONLY valid JSON.\n\n{user_input}",
                temperature=0.2,
            )
        except RateLimitError as e:
            raise RuntimeError(
                "OpenAI API quota is exhausted or billing is not enabled for this API account."
            ) from e

        raw = response.output_text.strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            return json.loads(cleaned)

    def _llm_text(self, instructions: str, user_input: str) -> str:
        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=instructions,
                input=user_input,
                temperature=0.2,
            )
        except RateLimitError as e:
            raise RuntimeError(
                "OpenAI API quota is exhausted or billing is not enabled for this API account."
            ) from e
        return response.output_text

    def plan(self, topic: str) -> Dict[str, Any]:
        return self._llm_json(
            PLANNER_PROMPT,
            f"Research topic:\n{topic}\n\nReturn the answer as JSON.",
        )

    def reflect(self, topic: str, evidence_items: List[Dict[str, Any]]) -> Dict[str, Any]:
        evidence_preview = build_evidence_block(evidence_items)
        return self._llm_json(
            REFLECTION_PROMPT,
            f"Topic:\n{topic}\n\nEvidence:\n{evidence_preview}\n\nReturn the answer as JSON.",
        )

    def generate_report(self, topic: str, evidence_items: List[Dict[str, Any]]) -> str:
        evidence_preview = build_evidence_block(evidence_items)
        return self._llm_text(
            REPORT_PROMPT,
            f"Topic:\n{topic}\n\nEvidence:\n{evidence_preview}",
        )

    def _collect_web_evidence(self, query: str) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        results = search_web(query, max_results=8)
        source_rows: List[Dict[str, Any]] = []
        evidence: List[Dict[str, Any]] = []

        for item in results:
            source_rows.append(item.to_dict())

        web_count = 0
        for item in results:
            if item.is_pdf:
                continue
            if web_count >= self.settings.max_web_docs:
                break
            try:
                page_text = fetch_webpage_text(item.url)
                if len(page_text.strip()) < 300:
                    continue
                evidence.append(
                    {
                        "type": "webpage",
                        "title": item.title,
                        "url": item.url,
                        "content": page_text,
                    }
                )
                web_count += 1
            except Exception:
                continue

        pdf_count = 0
        for item in results:
            if not item.is_pdf:
                continue
            if pdf_count >= self.settings.max_pdf_docs:
                break
            try:
                local_pdf = download_pdf(item.url)
                if not local_pdf:
                    continue
                pdf_data = extract_pdf_text(local_pdf, max_pages=self.settings.max_pdf_pages)
                if not is_text_useful(pdf_data["text"]):
                    continue
                evidence.append(
                    {
                        "type": "pdf",
                        "title": item.title or "PDF Source",
                        "url": item.url,
                        "content": pdf_data["text"][:8000],
                    }
                )
                pdf_count += 1
            except Exception:
                continue

        return evidence, source_rows

    def run(self, topic: str) -> Dict[str, Any]:
        plan = self.plan(topic)

        working_queries: List[str] = []
        working_queries.extend(plan.get("web_queries", []))
        working_queries.extend(plan.get("pdf_queries", []))

        all_evidence: List[Dict[str, Any]] = []
        all_sources: List[Dict[str, Any]] = []
        react_steps: List[Dict[str, str]] = []
        debug_steps: List[str] = []

        for round_idx in range(self.settings.max_search_rounds):
            debug_steps.append(f"=== Search Round {round_idx + 1} ===")

            queries_this_round = working_queries[: self.settings.max_queries_per_round]
            for query in queries_this_round:
                react_steps.append({"phase": "Reason", "content": f"Plan search query: {query}"})
                debug_steps.append(f"Searching: {query}")

                react_steps.append({"phase": "Act", "content": f"Use web search tool for query: {query}"})

                collected, sources = self._collect_web_evidence(query)
                all_sources.extend(sources)
                all_evidence.extend(collected)

                react_steps.append(
                    {"phase": "Observe", "content": f"Collected {len(collected)} evidence items from query: {query}"}
                )
                debug_steps.append(f"Collected evidence items: {len(collected)}")

            dedup_evidence: Dict[str, Dict[str, Any]] = {}
            for item in all_evidence:
                dedup_evidence[item["url"]] = item
            all_evidence = list(dedup_evidence.values())

            dedup_sources: Dict[str, Dict[str, Any]] = {}
            for item in all_sources:
                dedup_sources[item["url"]] = item
            all_sources = list(dedup_sources.values())

            react_steps.append(
                {"phase": "Reason", "content": "Reflect on the relevance and sufficiency of the collected evidence."}
            )
            reflection = self.reflect(topic, all_evidence)
            debug_steps.append(f"Reflection: {json.dumps(reflection, ensure_ascii=False)}")

            react_steps.append(
                {
                    "phase": "Observe",
                    "content": f"Reflection result: relevant={reflection.get('relevant')} sufficient={reflection.get('sufficient')}",
                }
            )

            if reflection.get("relevant") and reflection.get("sufficient"):
                react_steps.append({"phase": "Act", "content": "Generate the final structured report."})
                report = self.generate_report(topic, all_evidence)
                saved_files = save_report(topic, report, self.settings.output_dir)
                return {
                    "topic": topic,
                    "plan": plan,
                    "sources": all_sources,
                    "evidence": all_evidence,
                    "reflection": reflection,
                    "report": report,
                    "saved_files": saved_files,
                    "react_steps": react_steps,
                    "debug_steps": debug_steps,
                }

            next_queries = reflection.get("next_queries", []) or working_queries
            working_queries = list(dict.fromkeys(next_queries))
            react_steps.append(
                {
                    "phase": "Repeat",
                    "content": "Evidence was insufficient, so the agent refines the search and tries again.",
                }
            )

        react_steps.append(
            {
                "phase": "Act",
                "content": "Maximum search rounds reached. Generate the best possible report from available evidence.",
            }
        )
        report = self.generate_report(topic, all_evidence)
        saved_files = save_report(topic, report, self.settings.output_dir)
        return {
            "topic": topic,
            "plan": plan,
            "sources": all_sources,
            "evidence": all_evidence,
            "reflection": {
                "relevant": True,
                "sufficient": False,
                "reason": "Fallback report generated after maximum search rounds.",
            },
            "report": report,
            "saved_files": saved_files,
            "react_steps": react_steps,
            "debug_steps": debug_steps,
        }
