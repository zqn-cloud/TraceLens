"""Pluggable, OpenAI-compatible chat model with per-run usage accounting.

Everything TraceLens needs from a provider is chat completions, so any
OpenAI-compatible endpoint (DeepSeek, OpenAI, Moonshot, Gemini's compatibility layer,
a local vLLM server, ...) works by setting three variables in ``.env``:

    OPENAI_BASE_URL, OPENAI_API_KEY, MODEL
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DEFAULTS = {
    "OPENAI_BASE_URL": "https://api.deepseek.com",
    "MODEL": "deepseek-flash",
    "TEMPERATURE": "0.0",
    "MAX_TOKENS": "4096",
    "REQUEST_TIMEOUT": "180",
    "JUDGE_MODEL": "deepseek-v4-pro",
}


def setting(name: str) -> str:
    return os.environ.get(name, DEFAULTS.get(name, ""))


@dataclass
class UsageRecord:
    node: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    ok: bool = True


@dataclass
class Usage:
    records: list[UsageRecord] = field(default_factory=list)

    def add(self, rec: UsageRecord) -> None:
        self.records.append(rec)

    @property
    def prompt_tokens(self) -> int:
        return sum(r.prompt_tokens for r in self.records)

    @property
    def completion_tokens(self) -> int:
        return sum(r.completion_tokens for r in self.records)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def llm_calls(self) -> int:
        return len(self.records)

    def to_dict(self) -> dict:
        return {
            "llm_calls": self.llm_calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "records": [asdict(r) for r in self.records],
        }


class LLM:
    """Thin wrapper that returns text/JSON and records token usage per graph node."""

    def __init__(self, usage: Usage | None = None, model: str | None = None, temperature: float | None = None):
        self.usage = usage or Usage()
        self.model_name = model or setting("MODEL")
        self.client = ChatOpenAI(
            model=self.model_name,
            api_key=setting("OPENAI_API_KEY") or "missing-key",
            base_url=setting("OPENAI_BASE_URL"),
            temperature=setting("TEMPERATURE") if temperature is None else temperature,
            max_tokens=int(setting("MAX_TOKENS") or 4096),
            timeout=int(setting("REQUEST_TIMEOUT") or 180),
            max_retries=3,
        )

    def _invoke(self, node: str, system: str, user: str, json_mode: bool) -> str:
        messages = [SystemMessage(content=system), HumanMessage(content=user)]
        kwargs = {}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        t0 = time.time()
        try:
            resp = self.client.invoke(messages, **kwargs)
        except Exception:
            if not json_mode:
                raise
            kwargs.pop("response_format", None)
            resp = self.client.invoke(messages, **kwargs)
        usage = getattr(resp, "usage_metadata", None) or {}
        self.usage.add(UsageRecord(
            node=node, model=self.model_name,
            prompt_tokens=int(usage.get("input_tokens", 0)),
            completion_tokens=int(usage.get("output_tokens", 0)),
            latency_s=round(time.time() - t0, 2),
        ))
        return resp.content if isinstance(resp.content, str) else str(resp.content)

    def text(self, node: str, system: str, user: str) -> str:
        return self._invoke(node, system, user, json_mode=False)

    def json(self, node: str, system: str, user: str, retries: int = 2) -> dict:
        """Ask for a JSON object and robustly parse it (re-asking on malformed output)."""
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            prompt = user if attempt == 0 else user + "\n\nYour previous answer was not valid JSON. Reply with a single JSON object only."
            raw = self._invoke(node, system, prompt, json_mode=True)
            try:
                obj = parse_json(raw)
            except ValueError as e:
                last_err = e
                continue
            if isinstance(obj, dict):
                return obj
            last_err = ValueError("top-level JSON was not an object")
        raise ValueError(f"model did not return a JSON object: {last_err}")


def parse_json(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found")
    return json.loads(text[start:end + 1])


def describe_model() -> dict:
    return {"model": setting("MODEL"), "base_url": setting("OPENAI_BASE_URL"), "judge_model": setting("JUDGE_MODEL")}
