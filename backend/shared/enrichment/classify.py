"""Classify a part description into `Dept / Class / Fine / Classpath`.

Two layers, in this order:

1. **Keyword rules** over `vocab/taxonomy.py`. Deterministic, offline, and the
   source of truth for anything they can decide.
2. **A constrained LLM call**, only for descriptions the rules cannot place. The
   model is handed the complete classpath list and must return one of them
   verbatim; an off-list answer is discarded, not printed. That keeps the
   output inside the controlled vocabulary the brief demands ("a fluent
   description made of invented values scores zero").

When neither layer decides, all four columns stay blank and the row is flagged
for review. An unclassified row is a visible gap; a wrongly classified one
silently corrupts every description built on top of it.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from shared.enrichment.tokens import expand_abbreviations
from shared.llm_ranker import LlmSettings
from shared.vocab.taxonomy import (
    Category,
    category_for_classpath,
    classify_keywords,
    classpath_choices,
)

logger = logging.getLogger(__name__)

RULE_CONFIDENCE_BASE = 0.75
RULE_CONFIDENCE_CAP = 0.95
LLM_CONFIDENCE = 0.6

# Reasoning models spend real time before the first token; 6s timed out on
# every call and silently degraded to abstention.
LLM_TIMEOUT = 30.0

# Descriptions per request. One call per row would mean a 30s round trip for
# each of ~150 unclassified rows in a 1,000-row feed; batching makes that
# a handful of calls instead.
LLM_BATCH_SIZE = 25


@dataclass(frozen=True)
class Classification:
    category: Category
    confidence: float
    source: str  # "rules" | "llm"


def classify(
    description: str,
    *,
    llm: LlmSettings | None = None,
) -> Classification | None:
    """Best classification for one description, or None to abstain."""
    text = (description or "").strip()
    if not text:
        return None

    match = classify_keywords(text)
    if match is None:
        # Trade shorthand can hide the noun: `Ceiling Lt` → `Ceiling Light`.
        match = classify_keywords(expand_abbreviations(text))

    if match is not None:
        # More independent triggers firing is weak evidence of a better fit.
        confidence = min(RULE_CONFIDENCE_BASE + 0.05 * (match.hits - 1), RULE_CONFIDENCE_CAP)
        return Classification(category=match.category, confidence=confidence, source="rules")

    if llm is not None and llm.enabled:
        category = _classify_with_llm(text, llm)
        if category is not None:
            return Classification(category=category, confidence=LLM_CONFIDENCE, source="llm")

    return None


def classify_many(
    descriptions: list[str],
    *,
    llm: LlmSettings | None = None,
) -> list[Classification | None]:
    """Classify a list of descriptions, batching the LLM calls.

    Rules run per description first — they are free. Only what is left over
    goes to the model, in batches, which is what makes LLM classification
    affordable across a thousand-row feed.
    """
    results: list[Classification | None] = [classify(text, llm=None) for text in descriptions]

    if llm is None or not llm.enabled:
        return results

    pending = [
        (index, descriptions[index])
        for index, result in enumerate(results)
        if result is None and (descriptions[index] or "").strip()
    ]

    for start in range(0, len(pending), LLM_BATCH_SIZE):
        batch = pending[start : start + LLM_BATCH_SIZE]
        resolved = _classify_batch_with_llm([text for _, text in batch], llm)
        for (index, _), category in zip(batch, resolved):
            if category is not None:
                results[index] = Classification(
                    category=category, confidence=LLM_CONFIDENCE, source="llm"
                )

    return results


_BATCH_PROMPT = """You are classifying rows from an industrial distributor's catalogue.

For each numbered part description, choose the single best classpath from the
list below. Reply with JSON only, in this exact shape:

{{"results": [{{"n": 1, "classpath": "<copied exactly from the list>"}}, ...]}}

Use null for the classpath when none of them fit. Never invent a classpath.

Descriptions:
{descriptions}

Allowed classpaths:
{choices}"""


def _classify_batch_with_llm(
    descriptions: list[str], llm: LlmSettings
) -> list[Category | None]:
    """One request for many rows. Every answer is still checked against the list."""
    if not descriptions:
        return []

    prompt = _BATCH_PROMPT.format(
        descriptions="\n".join(
            f"{i}. {text}" for i, text in enumerate(descriptions, start=1)
        ),
        choices="\n".join(f"- {c}" for c in classpath_choices()),
    )

    try:
        raw = _call_llm(prompt, llm, max_tokens=120 * len(descriptions) + 400)
    except Exception:
        logger.debug("Batch LLM classification failed; abstaining", exc_info=True)
        return [None] * len(descriptions)

    payload = _parse_json_object(raw or "")
    if payload is None:
        return [None] * len(descriptions)

    out: list[Category | None] = [None] * len(descriptions)
    entries = payload.get("results")
    if not isinstance(entries, list):
        return out

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        index = entry.get("n")
        classpath = entry.get("classpath")
        if not isinstance(index, int) or not isinstance(classpath, str):
            continue
        if not 1 <= index <= len(descriptions):
            continue
        # The guard that matters, applied per answer: it must BE one of ours.
        category = category_for_classpath(classpath.strip())
        if category is None:
            logger.debug("Discarding off-list classpath %r", classpath)
            continue
        out[index - 1] = category

    return out


_PROMPT = """You are classifying an industrial distributor's catalogue row.

Part description: {description}

Choose the single best classpath from this list. Reply with JSON only:
{{"classpath": "<one entry copied exactly from the list>"}}

If none of them fit, reply {{"classpath": null}}. Do not invent a classpath.

List:
{choices}"""


def _classify_with_llm(description: str, llm: LlmSettings) -> Category | None:
    """Ask the model to pick one classpath. Anything off-list is discarded."""
    choices = classpath_choices()
    prompt = _PROMPT.format(
        description=description,
        choices="\n".join(f"- {c}" for c in choices),
    )

    try:
        raw = _call_llm(prompt, llm)
    except Exception:
        logger.debug("LLM classification failed; abstaining", exc_info=True)
        return None

    if not raw:
        return None

    classpath = _parse_classpath(raw)
    if not classpath:
        return None

    # The guard that matters: the answer must BE one of the offered values.
    category = category_for_classpath(classpath)
    if category is None:
        logger.debug("LLM returned an off-list classpath %r; discarding", classpath)
        return None
    return category


def _parse_json_object(raw: str) -> dict | None:
    """Pull the JSON object out of a model reply, code fences and all."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        _, _, text = text.partition("\n")
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _parse_classpath(raw: str) -> str | None:
    payload = _parse_json_object(raw)
    if payload is None:
        return None
    value = payload.get("classpath")
    return value.strip() if isinstance(value, str) else None


def _call_llm(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str | None:
    """Single completion call. Reuses the provider wiring from `llm_ranker`."""
    import httpx

    if llm.provider == "gemini":
        model = llm.model or "gemini-3.1-flash-lite"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        response = httpx.post(
            url,
            headers={"x-goog-api-key": llm.api_key or ""},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.0,
                    "maxOutputTokens": max_tokens,
                },
            },
            timeout=LLM_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        # A reply that hit the token cap can come back with no text part.
        parts = data["candidates"][0]["content"].get("parts") or []
        for part in parts:
            if isinstance(part.get("text"), str):
                return part["text"]
        return None

    if llm.provider == "groq":
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {llm.api_key or ''}"},
            json={
                "model": llm.model or "llama-3.1-8b-instant",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "max_tokens": max_tokens,
            },
            timeout=LLM_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    return None
