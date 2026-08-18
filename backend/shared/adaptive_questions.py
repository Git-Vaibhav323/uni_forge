"""Document-aware adaptive question planning.

Questions are derived from uploaded sources and the job's output goal — not from
a fixed catalog. When an LLM is configured, it reads document excerpts and
extracted fields, finds gaps for the desired output, and writes ONE contextual
question. Without an LLM, a deterministic fallback asks about missing extracted
fields or prompts for a source upload.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from shared.completeness import RequiredField, is_satisfied
from shared.goal_requirements import goal_output_brief
from shared.llm_ranker import LlmSettings, complete_json
from shared.question_engine import EVIDENCE_SATISFIES, JobContext

logger = logging.getLogger(__name__)

MAX_QUESTIONS_PER_JOB = 24
FIELD_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


@dataclass(frozen=True)
class AttributeSnapshot:
    name: str
    status: str
    raw_value: str
    quotes: tuple[str, ...]


@dataclass(frozen=True)
class AdaptivePlan:
    spec: RequiredField
    complete: bool = False


def _sanitize_field(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]+", "_", (name or "").lower().strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned or not FIELD_NAME_RE.match(cleaned):
        cleaned = "field_gap"
    return cleaned[:64]


def _settled_fields(ctx: JobContext, asked_fields: frozenset[str]) -> set[str]:
    settled: set[str] = set()
    for field, value in ctx.merged_answers.items():
        if is_satisfied(value):
            settled.add(field)
    for field in ctx.evidence_values:
        settled.add(field)
    settled |= asked_fields
    return settled


def _attribute_lines(attributes: list[AttributeSnapshot]) -> str:
    if not attributes:
        return "  (no fields extracted yet — run Re-scan on Evidence after upload)\n"
    lines: list[str] = []
    for attr in attributes[:40]:
        quote_hint = f' — e.g. "{attr.quotes[0][:80]}..."' if attr.quotes else ""
        value = f" = {attr.raw_value!r}" if attr.raw_value.strip() else ""
        lines.append(f"  - {attr.name} [{attr.status}]{value}{quote_hint}")
    return "\n".join(lines) + "\n"


def _excerpt_block(excerpts: list) -> str:
    if not excerpts:
        return "(no readable text from uploads yet)\n"
    parts: list[str] = []
    total = 0
    for ex in excerpts[:12]:
        chunk = f"--- {ex.document_name} (p.{ex.page}) ---\n{ex.text}\n"
        if total + len(chunk) > 9000:
            break
        parts.append(chunk)
        total += len(chunk)
    return "\n".join(parts)


def _build_prompt(
    ctx: JobContext,
    *,
    excerpts: list,
    attributes: list[AttributeSnapshot],
    asked_fields: frozenset[str],
    question_count: int,
) -> str:
    answered = [
        f"  {field}: {value!r}"
        for field, value in sorted(ctx.user_answers.items())
        if value
    ]
    goal_label = ctx.goal.replace("_", " ")

    return (
        "You plan ONE question at a time to complete a sourced product record.\n"
        "Read the uploaded source excerpts and extracted fields. Compare them to "
        "what the OUTPUT GOAL requires. Ask about the single most important GAP — "
        "something the output needs but the sources do not establish yet.\n\n"
        "Return JSON only:\n"
        "{\n"
        '  "complete": false,\n'
        '  "field": "snake_case_identifier",\n'
        '  "text": "Question for the operator, one sentence, reference the document when helpful",\n'
        '  "whyAsked": "Why this gap matters for THIS output goal",\n'
        '  "priority": "critical|high|medium",\n'
        '  "inputType": "text|select|number",\n'
        '  "options": ["only when inputType is select"]\n'
        "}\n\n"
        "If the sources plus user answers already cover what the output goal needs "
        "(gaps may remain as documented absences), return:\n"
        '{ "complete": true }\n\n'
        "Rules:\n"
        "- NEVER ask about a field already answered or clearly stated in excerpts.\n"
        "- field must be snake_case, derived from the document (e.g. coil_voltage, bundle_contents).\n"
        "- Reference filenames or quoted lines when the gap is document-specific.\n"
        "- Tailor the question to the job name, category, and output goal — not generic boilerplate.\n"
        "- Do not invent values; you are asking the operator to supply or confirm missing facts.\n"
        "- Prefer gaps that block the desired output over nice-to-have details.\n"
        f"- Question budget: {question_count}/{MAX_QUESTIONS_PER_JOB} already asked.\n\n"
        f"Job name: {ctx.name!r}\n"
        f"Output goal: {goal_label} ({ctx.goal})\n"
        f"Work type / category: {ctx.category}\n"
        f"Uploaded files: {', '.join(ctx.document_names) or 'none yet'}\n"
        f"Conflicting fields (resolve on Review, do not re-ask): {', '.join(ctx.conflicting_fields) or 'none'}\n\n"
        f"OUTPUT GOAL requires:\n{goal_output_brief(ctx.goal)}\n\n"
        "User answers so far:\n"
        + ("\n".join(answered) if answered else "  (none)\n")
        + "\nFields already asked (do not repeat):\n"
        + ("  " + ", ".join(sorted(asked_fields)) if asked_fields else "  (none)\n")
        + "\nExtracted record (from documents + answers):\n"
        + _attribute_lines(attributes)
        + "\nSource excerpts:\n"
        + _excerpt_block(excerpts)
    )


def _parse_plan(raw: str, settled: set[str]) -> AdaptivePlan | None:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None

    if payload.get("complete") is True:
        return AdaptivePlan(
            spec=RequiredField(
                field="_complete",
                text="",
                why_asked="",
                priority="low",
            ),
            complete=True,
        )

    field = _sanitize_field(str(payload.get("field", "")))
    if field in settled or field in {"_complete", "field_gap"}:
        return None

    qtext = str(payload.get("text") or "").strip()
    why = str(payload.get("whyAsked") or payload.get("why_asked") or "").strip()
    if not qtext or not why:
        return None

    priority = str(payload.get("priority") or "high").lower()
    if priority not in {"critical", "high", "medium", "low"}:
        priority = "high"

    input_type = str(payload.get("inputType") or payload.get("input_type") or "text").lower()
    options_raw = payload.get("options")
    options: tuple[str, ...] | None = None
    if input_type == "select" and isinstance(options_raw, list) and options_raw:
        options = tuple(str(o).strip() for o in options_raw if str(o).strip())
        input_type = "select"
    else:
        input_type = "number" if input_type == "number" else "text"

    return AdaptivePlan(
        spec=RequiredField(
            field=field,
            text=qtext,
            why_asked=why,
            priority=priority,
            input_type=input_type,
            options=options,
        )
    )


def _fallback_from_missing_attributes(
    ctx: JobContext,
    attributes: list[AttributeSnapshot],
    settled: set[str],
) -> AdaptivePlan | None:
    """Without LLM: ask about extracted fields still missing or unverified."""
    candidates: list[tuple[int, AttributeSnapshot]] = []
    priority_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    for attr in attributes:
        if attr.name in settled:
            continue
        if attr.status in {"conflicting", "needs_review"}:
            continue
        if attr.status in EVIDENCE_SATISFIES and attr.raw_value.strip():
            continue
        rank = priority_rank.get("high" if "pressure" in attr.name or "voltage" in attr.name else "medium", 9)
        candidates.append((rank, attr))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[1].name))
    attr = candidates[0][1]
    label = attr.name.replace("_", " ")
    doc = ctx.document_names[0] if ctx.document_names else "your upload"
    return AdaptivePlan(
        spec=RequiredField(
            field=attr.name,
            text=f"What is the {label} for “{ctx.name}”? Your file ({doc}) did not establish this clearly.",
            why_asked=f"The {ctx.goal.replace('_', ' ')} output needs this field sourced before it can print.",
            priority="high",
        )
    )


def _fallback_replacement_bootstrap(ctx: JobContext, settled: set[str]) -> AdaptivePlan | None:
    """Replacement jobs need the incumbent part before product discovery."""
    if "existing_part_number" not in settled:
        return AdaptivePlan(
            spec=RequiredField(
                field="existing_part_number",
                text=(
                    f"What part number, SKU, or product name is installed today for "
                    f"“{ctx.name}”? (This becomes the baseline for substitute selection.)"
                ),
                why_asked="The replacement catalog record must name the item being replaced.",
                priority="critical",
            )
        )
    if "reason_for_replacement" not in settled:
        return AdaptivePlan(
            spec=RequiredField(
                field="reason_for_replacement",
                text="Why must this item be replaced (obsolete, failed, upsize, spec change)?",
                why_asked="Replacement criteria drive which catalog candidates qualify.",
                priority="critical",
            )
        )
    if "target_specification" not in settled:
        return AdaptivePlan(
            spec=RequiredField(
                field="target_specification",
                text=(
                    "What must the substitute meet (ratings, interface, certifications, "
                    "capacity)? Reference your upload where possible."
                ),
                why_asked="Structured product matching needs explicit duty requirements.",
                priority="high",
            )
        )
    return None


def _fallback_bootstrap(ctx: JobContext, settled: set[str]) -> AdaptivePlan | None:
    """No documents and nothing extracted — one scope question or upload prompt."""
    if "output_scope" in settled:
        return None
    if ctx.document_names:
        return AdaptivePlan(
            spec=RequiredField(
                field="source_clarification",
                text=(
                    f"What is the most important fact “{ctx.name}” must state in the "
                    f"{ctx.goal.replace('_', ' ')} that your upload did not make clear?"
                ),
                why_asked="Sources were uploaded but key output facts are still unstated.",
                priority="critical",
            )
        )
    return AdaptivePlan(
        spec=RequiredField(
            field="output_scope",
            text=(
                f"What should this {ctx.goal.replace('_', ' ')} cover for “{ctx.name}”? "
                "Upload a datasheet, catalog, or spec file on the Evidence step for tighter questions."
            ),
            why_asked="Without a source file, the desk needs your intent before it can ground the record.",
            priority="critical",
        )
    )


def plan_adaptive_question(
    settings: LlmSettings,
    ctx: JobContext,
    *,
    excerpts: list,
    attributes: list[AttributeSnapshot],
    asked_fields: frozenset[str],
    question_count: int,
) -> AdaptivePlan | None:
    """Return the next document-aware question, or complete=True, or None."""
    if question_count >= MAX_QUESTIONS_PER_JOB:
        return AdaptivePlan(
            spec=RequiredField(field="_complete", text="", why_asked="", priority="low"),
            complete=True,
        )

    settled = _settled_fields(ctx, asked_fields)

    if settings.enabled and (excerpts or attributes or ctx.document_names):
        prompt = _build_prompt(
            ctx,
            excerpts=excerpts,
            attributes=attributes,
            asked_fields=asked_fields,
            question_count=question_count,
        )
        raw = complete_json(settings, prompt, timeout=20.0, max_tokens=512, temperature=0.25)
        if raw:
            plan = _parse_plan(raw, settled)
            if plan is not None:
                if plan.complete and question_count == 0 and not ctx.user_answers:
                    # Don't finish before any interaction unless sources are rich.
                    pass
                elif plan.complete:
                    return plan
                else:
                    return plan
            logger.warning("Adaptive planner returned unparseable JSON; using fallback")

    plan = _fallback_from_missing_attributes(ctx, attributes, settled)
    if plan is not None:
        return plan

    if question_count == 0 or not ctx.user_answers:
        if ctx.goal == "replacement_recommendation":
            plan = _fallback_replacement_bootstrap(ctx, settled)
            if plan is not None:
                return plan
        return _fallback_bootstrap(ctx, settled)

    # Enough answered and nothing left to ask deterministically.
    if ctx.user_answers and (excerpts or attributes):
        return AdaptivePlan(
            spec=RequiredField(field="_complete", text="", why_asked="", priority="low"),
            complete=True,
        )

    return None
