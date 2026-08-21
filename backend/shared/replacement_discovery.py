"""Discover substitute catalog products from job requirements."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.catalog_parser import CatalogPart, parse_catalog_csv
from shared.category_catalog import is_industrial_category
from shared.db.models import AttributeRow, DocumentRow, ProjectRow, QuestionRow
from shared.llm_ranker import LlmSettings, complete_json
from shared.replacement_fulfillment import (
    build_requirement_profile,
    build_tech_candidates,
)

REPLACEMENT_CATALOG_DOC_PREFIX = "doc-replacement-"
MAX_CANDIDATES = 3
TOP_RANK_POOL = 40

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "into",
        "your",
        "must",
        "should",
        "have",
        "will",
        "are",
        "was",
        "not",
        "all",
    }
)


@dataclass
class ReplacementCriteria:
    existing_part: str = ""
    reason: str = ""
    search_terms: list[str] = field(default_factory=list)
    requirement_text: str = ""
    answers: dict[str, str] = field(default_factory=dict)


def _answers_from_questions(question_rows: list[QuestionRow]) -> dict[str, str]:
    answers: dict[str, str] = {}
    for row in question_rows:
        if row.status == "answered" and row.answer:
            answers[row.field] = row.answer.strip()
    return answers


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-_/+.]{1,}", (text or "").lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 2]


def build_replacement_criteria(
    *,
    project: ProjectRow,
    attributes: list[AttributeRow],
    question_rows: list[QuestionRow],
) -> ReplacementCriteria:
    answers = _answers_from_questions(question_rows)

    chunks: list[str] = [project.name, project.category]
    for key in (
        "existing_part_number",
        "reason_for_replacement",
        "target_specification",
        "replacement_product_name",
        "replacement_product_part_number",
        "replacement_product_manufacturer",
        "installed_frontend_framework_version",
        "customer_requirement",
        "model",
        "manufacturer",
        "description",
    ):
        if answers.get(key):
            chunks.append(answers[key])

    for attr in attributes:
        if (attr.raw_value or "").strip():
            chunks.append(f"{attr.name}: {attr.raw_value}")

    requirement_text = "\n".join(chunks)
    terms: list[str] = []
    seen: set[str] = set()
    for token in _tokenize(requirement_text):
        if token in seen:
            continue
        seen.add(token)
        terms.append(token)

    profile = build_requirement_profile(answers=answers, requirement_text=requirement_text)

    return ReplacementCriteria(
        existing_part=profile.incumbent or answers.get("existing_part_number", "").strip(),
        reason=profile.reason or answers.get("reason_for_replacement", "").strip(),
        search_terms=terms,
        requirement_text=requirement_text,
        answers=answers,
    )


def _score_part(part: CatalogPart, criteria: ReplacementCriteria) -> float:
    blob = " ".join(
        [
            part.mfg_part_num,
            part.part_desc,
            part.part_manuf,
            part.e1_brand,
            part.dib_brand,
            part.unilog_brand,
        ]
    ).lower()
    if not blob.strip():
        return 0.0

    score = 0.0
    if criteria.existing_part and criteria.existing_part.lower() in blob:
        score += 10.0

    for term in criteria.search_terms:
        if term in blob:
            score += 1.0

    if criteria.reason:
        for term in _tokenize(criteria.reason):
            if term in blob:
                score += 0.5

    return score


def rank_catalog_parts(
    parts: list[CatalogPart], criteria: ReplacementCriteria
) -> list[CatalogPart]:
    if not parts:
        return []
    scored = [(part, _score_part(part, criteria)) for part in parts]
    scored.sort(key=lambda item: (-item[1], item[0].row_index))
    positive = [part for part, value in scored if value > 0]
    if positive:
        return positive[:TOP_RANK_POOL]
    return [part for part, _ in scored[:TOP_RANK_POOL]]


def _llm_pick_candidates(
    settings: LlmSettings,
    ranked: list[CatalogPart],
    criteria: ReplacementCriteria,
) -> list[CatalogPart]:
    if not settings.enabled or not ranked:
        return ranked[:MAX_CANDIDATES]

    lines = []
    for part in ranked[:25]:
        lines.append(
            f"{part.row_index}: {part.mfg_part_num} | {part.part_desc[:120]} | {part.part_manuf}"
        )

    prompt = (
        "Pick up to 3 catalog replacement candidates for this job.\n"
        "Return JSON only: {\"rowIndexes\": [1, 2]}\n"
        "Choose parts that best match the installed item, reason for replacement, "
        "and technical requirements. Use only indexes from the list.\n\n"
        f"Job requirements:\n{criteria.requirement_text[:4000]}\n\n"
        f"Installed / target part hint: {criteria.existing_part or 'unknown'}\n"
        f"Replacement reason: {criteria.reason or 'unknown'}\n\n"
        "Catalog rows:\n" + "\n".join(lines)
    )
    raw = complete_json(settings, prompt, timeout=25.0, max_tokens=256, temperature=0.1)
    if not raw:
        return ranked[:MAX_CANDIDATES]

    try:
        payload = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))
        indexes = payload.get("rowIndexes") or payload.get("row_indexes") or []
    except json.JSONDecodeError:
        return ranked[:MAX_CANDIDATES]

    by_index = {part.row_index: part for part in ranked}
    picked: list[CatalogPart] = []
    for index in indexes:
        if isinstance(index, int) and index in by_index:
            picked.append(by_index[index])
        if len(picked) >= MAX_CANDIDATES:
            break
    return picked or ranked[:MAX_CANDIDATES]


def _part_from_identity(mpn: str, desc: str, manufacturer: str, row_index: int) -> CatalogPart:
    return CatalogPart(
        row_index=row_index,
        mfg_part_num=mpn,
        part_desc=desc or mpn,
        e1_brand="",
        unilog_brand="",
        dib_brand="",
        part_manuf=manufacturer,
        e1_brand_norm=None,
        unilog_brand_norm=None,
        dib_brand_norm=None,
        part_manuf_norm=manufacturer or None,
    )


def _synthetic_parts_from_record(
    attributes: list[AttributeRow], criteria: ReplacementCriteria
) -> list[CatalogPart]:
    by_name = {attr.name: (attr.raw_value or "").strip() for attr in attributes}
    mpn = criteria.existing_part or by_name.get("model") or by_name.get("part_number") or ""
    if not mpn:
        return []
    manufacturer = by_name.get("manufacturer") or by_name.get("manufacturer_name") or ""
    desc = by_name.get("description") or criteria.reason or mpn
    return [_part_from_identity(mpn, desc, manufacturer, row_index=9001)]


def load_catalog_parts_for_project(db: Session, project_id: str) -> list[CatalogPart]:
    """Read + parse every uploaded catalog CSV for this job.

    Each call re-fetches every catalog document from object storage and
    re-parses it, and a single `generate_output` for a replacement job used to
    call this three times (discovery's own gate check, discovery's ranking
    read, and fulfillment's "has an uploaded catalog?" check) — three S3
    round-trips and three CSV parses for data that cannot have changed within
    one request. Cache it on the session: one `generate_output` call owns one
    fresh `Session` (see `shared/task_jobs.py:run_job`), so `db.info` is
    exactly request-scoped and never serves another job's data.
    """
    cache_key = ("catalog_parts", project_id)
    cached = db.info.get(cache_key)
    if cached is not None:
        return cached

    from services.evidence_service.repository import _read_pdf_bytes

    documents = list(
        db.scalars(
            select(DocumentRow)
            .where(DocumentRow.project_id == project_id, DocumentRow.type == "catalog")
            .order_by(DocumentRow.uploaded_at.asc())
        ).all()
    )
    parts: list[CatalogPart] = []
    for doc in documents:
        if doc.id.startswith(REPLACEMENT_CATALOG_DOC_PREFIX):
            continue
        try:
            data = _read_pdf_bytes(doc.storage_key)
            parts.extend(parse_catalog_csv(data, filename=doc.filename))
        except Exception:
            continue
    db.info[cache_key] = parts
    return parts


def _is_tech_replacement(project: ProjectRow) -> bool:
    if is_industrial_category(project.category):
        return False
    hay = (project.category or "").lower()
    return any(
        token in hay
        for token in ("software", "app", "tech", "frontend", "upgrade", "stack", "web")
    )


def discover_replacement_candidates(
    db: Session,
    project: ProjectRow,
    *,
    llm: LlmSettings | None = None,
    document_excerpt: str = "",
) -> list[CatalogPart]:
    """Rank catalog rows or fulfill tech-stack replacements from requirements."""
    attributes = list(
        db.scalars(select(AttributeRow).where(AttributeRow.project_id == project.id)).all()
    )
    question_rows = list(
        db.scalars(select(QuestionRow).where(QuestionRow.project_id == project.id)).all()
    )
    criteria = build_replacement_criteria(
        project=project,
        attributes=attributes,
        question_rows=question_rows,
    )

    profile = build_requirement_profile(
        answers=criteria.answers,
        requirement_text=criteria.requirement_text,
        document_excerpt=document_excerpt,
    )

    if _is_tech_replacement(project) or not load_catalog_parts_for_project(db, project.id):
        tech_parts = build_tech_candidates(profile)
        if tech_parts:
            return tech_parts

    catalog_parts = load_catalog_parts_for_project(db, project.id)
    if catalog_parts:
        ranked = rank_catalog_parts(catalog_parts, criteria)
        settings = llm or LlmSettings(provider="off", api_key=None)
        return _llm_pick_candidates(settings, ranked, criteria)

    tech_parts = build_tech_candidates(profile)
    if tech_parts:
        return tech_parts

    synthetic = _synthetic_parts_from_record(attributes, criteria)
    return synthetic[:MAX_CANDIDATES]
