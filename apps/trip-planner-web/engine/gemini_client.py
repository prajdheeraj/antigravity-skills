"""Gemini Interactions API client wrapper for the Multi-Agent Trip Planner.

Uses the official `google-genai` SDK (>= 3.8.0) Interactions API (`client.interactions.create`)
with `gemini-helium` (default), Google Search grounding (`{"type": "google_search"}`),
and structured JSON `response_format`.

If `google-genai` is not installed yet (for example on bare system Python),
automatically falls back to the official Gemini Interactions REST endpoint
using Python's built-in `urllib.request` so live multi-agent mode still works
with zero external packages once `GEMINI_API_KEY` is provided.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_MODEL = "gemini-helium"
ALLOWED_MODELS = (
    "gemini-helium",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-3.5-flash-lite",
)

try:
    from google import genai  # type: ignore

    HAS_GENAI_SDK = True
except Exception:
    genai = None
    HAS_GENAI_SDK = False


def load_dotenv_file(dotenv_path: str) -> Dict[str, str]:
    """Minimal zero-dependency .env parser."""
    loaded: Dict[str, str] = {}
    if not os.path.isfile(dotenv_path):
        return loaded
    with open(dotenv_path, "r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
            loaded[key] = val
    return loaded


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Parse JSON safely, stripping markdown fences if present."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Model returned empty output.")

    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {"data": parsed}
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        raise


def _extract_citations_from_rest(resp_json: Dict[str, Any]) -> List[Dict[str, str]]:
    """Extract grounding URL citations from Interactions REST response steps."""
    citations: List[Dict[str, str]] = []
    seen = set()
    for step in resp_json.get("steps") or []:
        if step.get("type") != "model_output":
            continue
        for block in step.get("content") or []:
            for ann in block.get("annotations") or []:
                url = ann.get("url") or (ann.get("url_citation") or {}).get("url")
                title = ann.get("title") or (ann.get("url_citation") or {}).get("title") or url
                if url and url not in seen:
                    seen.add(url)
                    citations.append({"title": str(title), "url": str(url)})
    return citations[:12]


def _extract_text_from_rest(resp_json: Dict[str, Any]) -> str:
    """Extract trailing model_output text from Interactions REST response."""
    chunks: List[str] = []
    for step in resp_json.get("steps") or []:
        if step.get("type") == "model_output":
            for block in step.get("content") or []:
                if block.get("type") == "text" and block.get("text"):
                    chunks.append(block["text"])
    return "\n".join(chunks).strip()


class GeminiInteractionsRunner:
    """Calls the Gemini Interactions API for individual specialist agents."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: int = 120,
    ) -> None:
        self.api_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        chosen_model = (model or os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL).strip()
        self.model = chosen_model if chosen_model in ALLOWED_MODELS else DEFAULT_MODEL
        self.timeout_seconds = timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def transport_name(self) -> str:
        return "google-genai-sdk" if HAS_GENAI_SDK else "interactions-rest-stdlib"

    def run_json_agent(
        self,
        system_instruction: str,
        user_prompt: str,
        json_schema: Dict[str, Any],
        use_google_search: bool = True,
    ) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
        """Execute one Interactions API call returning structured JSON + citations."""
        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Get a key at "
                "https://aistudio.google.com/app/api-keys"
            )

        if HAS_GENAI_SDK:
            return self._call_via_sdk(
                system_instruction=system_instruction,
                user_prompt=user_prompt,
                json_schema=json_schema,
                use_google_search=use_google_search,
            )
        return self._call_via_rest(
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            json_schema=json_schema,
            use_google_search=use_google_search,
        )

    def _call_via_sdk(
        self,
        system_instruction: str,
        user_prompt: str,
        json_schema: Dict[str, Any],
        use_google_search: bool,
    ) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
        client = genai.Client(api_key=self.api_key)
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "system_instruction": system_instruction,
            "input": user_prompt,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": json_schema,
            },
        }
        if use_google_search:
            kwargs["tools"] = [{"type": "google_search"}]

        interaction = client.interactions.create(**kwargs)
        output_text = getattr(interaction, "output_text", None) or ""
        citations: List[Dict[str, str]] = []
        seen = set()
        for step in getattr(interaction, "steps", None) or []:
            if getattr(step, "type", None) != "model_output":
                continue
            for block in getattr(step, "content", None) or []:
                for ann in getattr(block, "annotations", None) or []:
                    url = getattr(ann, "url", None)
                    title = getattr(ann, "title", None) or url
                    if url and url not in seen:
                        seen.add(url)
                        citations.append({"title": str(title), "url": str(url)})
        return _extract_json_object(output_text), citations[:12]

    def _call_via_rest(
        self,
        system_instruction: str,
        user_prompt: str,
        json_schema: Dict[str, Any],
        use_google_search: bool,
    ) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
        url = "https://generativelanguage.googleapis.com/v1beta/interactions"
        body: Dict[str, Any] = {
            "model": self.model,
            "system_instruction": system_instruction,
            "input": user_prompt,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": json_schema,
            },
        }
        if use_google_search:
            body["tools"] = [{"type": "google_search"}]

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
                "Api-Revision": "2026-05-20",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini Interactions API HTTP {exc.code}: {err_body[:500]}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Network error calling Gemini API: {exc}") from exc

        text = _extract_text_from_rest(resp_json)
        citations = _extract_citations_from_rest(resp_json)
        return _extract_json_object(text), citations
