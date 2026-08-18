"""Extract URLs from job sources, scrape selectively, validate before storing evidence."""

from __future__ import annotations

import hashlib
import logging
import re
import time
import uuid
from dataclasses import dataclass
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.evidence_service.extraction import Hit, parse_page
from shared.db.models import AttributeEvidenceRow, AttributeRow, DocumentRow, ProjectRow
from shared.html_text import html_to_text
from shared.question_filter import field_needs_user_input

logger = logging.getLogger(__name__)

URL_RE = re.compile(r"https?://[^\s<>\"')\]}]+", re.IGNORECASE)
MIN_CONTENT_CHARS = 100
MAX_CONTENT_CHARS = 500_000
MAX_URLS_PER_RUN = 5
SCRAPE_TIMEOUT = 10.0
MIN_RELEVANCE = 0.65

BLOCKED_HOST_SUFFIXES = (
    "twitter.com",
    "x.com",
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "doubleclick.net",
    "googletagmanager.com",
    "google-analytics.com",
)


@dataclass(frozen=True)
class ScrapedContent:
    url: str
    text: str
    confidence: float


def _host_allowed(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    for blocked in BLOCKED_HOST_SUFFIXES:
        if host == blocked or host.endswith(f".{blocked}"):
            return False
    return True


def _normalize_url(url: str) -> str:
    return url.rstrip(".,;)")


def extract_urls_from_text(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in URL_RE.findall(text or ""):
        url = _normalize_url(match)
        if url in seen or not _host_allowed(url):
            continue
        seen.add(url)
        found.append(url)
    return found


def _field_keywords(field: str) -> set[str]:
    parts = re.split(r"[_\s-]+", field.lower())
    return {p for p in parts if len(p) > 2}


def relevance_score(text: str, field: str) -> float:
    """Keyword overlap between scraped text and a target field name."""
    hay = (text or "").lower()
    if not hay.strip():
        return 0.0
    keys = _field_keywords(field)
    if not keys:
        return 0.0
    hits = sum(1 for key in keys if key in hay)
    ratio = hits / len(keys)
    if ratio >= 0.8:
        return 0.85
    if ratio >= 0.5:
        return 0.7
    if ratio >= 0.34:
        return 0.55
    return 0.4


def scrape_url(url: str) -> str | None:
    """Fetch URL and return plain text, or None on failure."""
    from services.file_service.web_fetch import WebFetchError, fetch_web_page

    try:
        html, final_url = fetch_web_page(url)
    except WebFetchError as exc:
        logger.info("Web scrape skipped %s: %s", url, exc)
        return None

    text = html_to_text(html) if "<" in html[:500].lower() else html
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < MIN_CONTENT_CHARS or len(text) > MAX_CONTENT_CHARS:
        return None
    return text


def scrape_and_validate(url: str, target_field: str) -> ScrapedContent | None:
    text = scrape_url(url)
    if not text:
        return None
    score = relevance_score(text, target_field)
    if score < MIN_RELEVANCE:
        logger.info(
            "Discarded scrape for %s → %s (relevance %.2f)",
            target_field,
            url,
            score,
        )
        return None
    return ScrapedContent(url=url, text=text, confidence=score)


def _existing_scraped_urls(db: Session, project_id: str) -> set[str]:
    rows = db.scalars(
        select(AttributeEvidenceRow.document_name).where(
            AttributeEvidenceRow.attribute_id.in_(
                select(AttributeRow.id).where(AttributeRow.project_id == project_id)
            ),
            AttributeEvidenceRow.document_type == "web",
        )
    ).all()
    return {row for row in rows if row.startswith("http")}


def extract_urls_from_documents(db: Session, project_id: str) -> list[str]:
    """Collect deduplicated public URLs from uploads and attribute values."""
    from services.evidence_service.repository import _read_pdf_bytes, _pages_from_bytes

    urls: list[str] = []
    seen: set[str] = set()
    already = _existing_scraped_urls(db, project_id)

    documents = list(
        db.scalars(
            select(DocumentRow)
            .where(DocumentRow.project_id == project_id)
            .order_by(DocumentRow.uploaded_at.asc())
        ).all()
    )
    for doc in documents:
        if doc.source_url and _host_allowed(doc.source_url):
            u = _normalize_url(doc.source_url)
            if u not in seen and u not in already:
                seen.add(u)
                urls.append(u)
        if doc.type not in {"pdf", "document", "web", "html", "webpage", "catalog"}:
            continue
        try:
            data = _read_pdf_bytes(doc.storage_key)
            pages = _pages_from_bytes(data, doc.type, doc.filename)
        except Exception:
            continue
        for page in pages:
            for u in extract_urls_from_text(page):
                if u not in seen and u not in already:
                    seen.add(u)
                    urls.append(u)

    for row in db.scalars(
        select(AttributeRow).where(AttributeRow.project_id == project_id)
    ).all():
        for u in extract_urls_from_text(row.raw_value or ""):
            if u not in seen and u not in already:
                seen.add(u)
                urls.append(u)

    return urls[:MAX_URLS_PER_RUN]


def _apply_hit(
    db: Session,
    *,
    project: ProjectRow,
    attr: AttributeRow,
    hit: Hit,
    scrape_confidence: float,
    now,
) -> bool:
    quote = hit.quote[:500] if hit.quote else hit.raw_value[:200]
    existing = list(
        db.scalars(
            select(AttributeEvidenceRow).where(
                AttributeEvidenceRow.attribute_id == attr.id,
                AttributeEvidenceRow.document_name == hit.document_name,
            )
        ).all()
    )
    if existing:
        return False

    db.add(
        AttributeEvidenceRow(
            id=f"ev-{uuid.uuid4().hex[:12]}",
            attribute_id=attr.id,
            document_id=hit.document_id,
            document_name=hit.document_name,
            document_type="web",
            page=hit.page,
            quote=quote,
            value=hit.raw_value,
            unit=hit.unit,
        )
    )

    if not (attr.raw_value or "").strip():
        attr.raw_value = hit.raw_value
        attr.normalized_value = hit.normalized
        attr.unit = hit.unit or attr.unit
        attr.confidence = min(0.95, scrape_confidence)
        attr.status = "known"
        attr.updated_at = now
    elif attr.status == "unverified":
        attr.confidence = max(attr.confidence, min(0.9, scrape_confidence))
        if attr.confidence >= 0.82:
            attr.status = "known"
        attr.updated_at = now
    return True


def enrich_from_scraped_urls(
    db: Session,
    project: ProjectRow,
    *,
    goal: str,
    category: str,
) -> int:
    """Scrape URLs found in sources; add evidence only when relevance is high."""
    urls = extract_urls_from_documents(db, project.id)
    if not urls:
        return 0

    attrs = list(
        db.scalars(select(AttributeRow).where(AttributeRow.project_id == project.id)).all()
    )
    if not attrs:
        return 0

    ev_map: dict[str, list[AttributeEvidenceRow]] = {}
    for row in db.scalars(
        select(AttributeEvidenceRow).where(
            AttributeEvidenceRow.attribute_id.in_([a.id for a in attrs])
        )
    ).all():
        ev_map.setdefault(row.attribute_id, []).append(row)

    targets = [
        attr
        for attr in attrs
        if field_needs_user_input(
            attr.name,
            goal=goal,
            category=category,
            attr=attr,
            evidence=ev_map.get(attr.id, []),
        )
        and attr.status in {"missing", "unverified"}
    ]

    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    applied = 0

    for index, url in enumerate(urls):
        if index > 0:
            time.sleep(0.5)
        for attr in targets:
            scraped = scrape_and_validate(url, attr.name)
            if scraped is None:
                continue
            doc_id = f"web-{hashlib.sha256(url.encode()).hexdigest()[:10]}"
            hits = parse_page(
                text=scraped.text,
                page=1,
                document_id=doc_id,
                document_name=scraped.url,
                document_type="web",
            )
            field_hits = [h for h in hits if h.field == attr.name]
            if not field_hits:
                continue
            if _apply_hit(
                db,
                project=project,
                attr=attr,
                hit=field_hits[0],
                scrape_confidence=scraped.confidence,
                now=now,
            ):
                applied += 1
                break

    if applied:
        db.flush()
    return applied
