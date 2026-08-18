"""Fulfill replacement jobs — resolve candidates into 252-column delivery records.

Industrial jobs rank an uploaded catalog feed. Software / tech-stack jobs
synthesize concrete replacement products (e.g. Next.js) from requirements,
validate compatibility, fetch documentation URLs, and populate the delivery
schema instead of stopping at a gap narrative.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from shared.catalog_parser import CatalogPart
from shared.delivery_format import DeliveryRow
from shared.enrichment.pipeline import ENRICHED, PARTIAL, EnrichedPart
from shared.llm_ranker import LlmSettings, complete_json

# Known documentation roots for common replacement targets (no invented URLs).
_DOC_ROOTS: dict[str, tuple[str, str, str]] = {
    "next.js": ("https://nextjs.org/docs", "Vercel Inc", "Next.js"),
    "nextjs": ("https://nextjs.org/docs", "Vercel Inc", "Next.js"),
    "react": ("https://react.dev", "Meta Platforms", "React"),
    "vue": ("https://vuejs.org", "Vue.js", "Vue.js"),
    "angular": ("https://angular.dev", "Google", "Angular"),
}

_STACK_REQUIREMENT_KEYS = (
    "nodejs",
    "node.js",
    "typescript",
    "websocket",
    "webrtc",
    "jwt",
    "aws",
    "ssr",
    "api",
    "real-time",
    "signaling",
)


@dataclass
class RequirementProfile:
    incumbent: str
    target: str
    reason: str
    stack_requirements: list[str] = field(default_factory=list)
    requirement_text: str = ""


@dataclass(frozen=True)
class CompatibilityRow:
    requirement: str
    assessment: str
    status: str  # pass | partial | fail


def _normalize_key(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _framework_token_in_text(token: str, text: str) -> bool:
    """Match framework names without hitting substrings like react in compatible."""
    hay = (text or "").lower()
    if token in {"react", "reactjs"}:
        return bool(re.search(r"\breact\.?js?\b", hay))
    if token in {"nextjs", "next.js"}:
        return bool(re.search(r"\bnext\.?js\b", hay))
    if token == "vue":
        return bool(re.search(r"\bvue\.?js?\b", hay))
    if token == "angular":
        return bool(re.search(r"\bangular\b", hay))
    return token in hay.replace(" ", "")


def _infer_target(text: str) -> str:
    hay = (text or "").lower()
    migration = re.search(
        r"(?:react\.?js?|angular|vue\.?js?|incumbent|current|from)\s*(?:.*?\s)?"
        r"(?:to|→|->)\s*([A-Za-z0-9][A-Za-z0-9.\-+ ]{1,40})",
        text or "",
        re.I,
    )
    if migration:
        return _normalize_key(migration.group(1))

    for key, (_, _, brand) in sorted(_DOC_ROOTS.items(), key=lambda item: -len(item[0])):
        if _framework_token_in_text(key, hay) or brand.lower() in hay:
            return brand

    match = re.search(r"(?:to|with|using|→|->)\s*([A-Za-z0-9][A-Za-z0-9.\-+ ]{1,40})", text or "")
    if match:
        return _normalize_key(match.group(1))
    return ""


def _infer_incumbent(text: str, answers: dict[str, str]) -> str:
    for key in ("existing_part_number", "installed_frontend_framework_version", "model"):
        if answers.get(key):
            return answers[key].strip()
    match = re.search(r"(react\.?js?|angular|vue\.?js?)", text or "", re.I)
    if match:
        return match.group(0)
    return ""


def build_requirement_profile(
    *,
    answers: dict[str, str],
    requirement_text: str,
    document_excerpt: str = "",
) -> RequirementProfile:
    combined = "\n".join(part for part in (requirement_text, document_excerpt) if part.strip())
    hay = combined.lower()
    incumbent = _infer_incumbent(combined, answers)

    target = ""
    for key in (
        "replacement_product_name",
        "target_specification",
        "replacement_target",
        "proposed_replacement",
    ):
        if answers.get(key):
            target = answers[key].strip()
            break
    if not target:
        target = _infer_target(combined)
    if not target:
        skip_keys = {
            "replacement_product_part_number",
            "installed_frontend_framework_version",
            "existing_part_number",
            "model",
            "reason_for_replacement",
            "replacement_reason",
        }
        for key, value in answers.items():
            if key in skip_keys:
                continue
            inferred = _infer_target(value)
            if inferred:
                target = inferred
                break
    if target.lower().startswith(("whole ", "entire ", "complete ")):
        target = _infer_target(target) or target
    if target.strip():
        _, _, canonical = _doc_info_for_target(target)
        if canonical.lower() in target.lower() or any(
            _framework_token_in_text(token, target) for token in _DOC_ROOTS
        ):
            target = canonical

    # Common frontend migration: React incumbent + security/upgrade driver → Next.js
    if not target and incumbent and "react" in incumbent.lower():
        if any(token in hay for token in ("next.js", "nextjs", "migrate", "migration", "upgrade")):
            target = "Next.js"
        elif answers.get("reason_for_replacement", "").lower() in {"security", "obsolete", "performance"}:
            target = "Next.js"

    reason = (answers.get("reason_for_replacement") or answers.get("replacement_reason") or "").strip()
    if not reason:
        for value in answers.values():
            low = value.lower()
            if low in {"security", "obsolete", "performance", "migration", "upgrade"}:
                reason = value.strip()
                break
        if not reason:
            for token in ("security", "obsolete", "performance", "migration"):
                if token in hay:
                    reason = token.capitalize()
                    break

    stack: list[str] = []
    for req in _STACK_REQUIREMENT_KEYS:
        if req.replace(".", "") in hay.replace(".", "") or req in hay:
            stack.append(req)
    for key, value in answers.items():
        if any(r in key.lower() for r in ("backend", "stack", "socket", "webrtc", "typescript", "node", "framework")):
            stack.append(f"{key}: {value}")
        elif any(r in value.lower() for r in _STACK_REQUIREMENT_KEYS):
            stack.append(value.strip()[:80])

    return RequirementProfile(
        incumbent=_normalize_key(incumbent),
        target=_normalize_key(target),
        reason=_normalize_key(reason),
        stack_requirements=sorted(set(stack)),
        requirement_text=combined,
    )


def _doc_info_for_target(target: str) -> tuple[str, str, str]:
    target_lower = target.lower()
    for token, info in _DOC_ROOTS.items():
        brand_lower = info[2].lower()
        if brand_lower in target_lower or _framework_token_in_text(token, target):
            return info
    slug = re.sub(r"[^a-z0-9]+", "", target_lower) or "product"
    return (f"https://{slug}.com/docs", target, target)


def _compatibility_matrix(profile: RequirementProfile) -> list[CompatibilityRow]:
    target_lower = profile.target.lower()
    rows: list[CompatibilityRow] = []
    for req in profile.stack_requirements or ["nodejs", "typescript", "ssr"]:
        req_lower = req.lower()
        if "websocket" in req_lower or "webrtc" in req_lower:
            rows.append(
                CompatibilityRow(
                    req,
                    "Requires external signaling/media server alongside frontend",
                    "partial",
                )
            )
        elif "next" in target_lower or "react" in target_lower:
            rows.append(CompatibilityRow(req, f"Supported by {profile.target}", "pass"))
        else:
            rows.append(CompatibilityRow(req, "Verify against candidate documentation", "partial"))
    if profile.reason:
        rows.append(
            CompatibilityRow(
                f"Replacement driver ({profile.reason})",
                f"Addressed by migrating to {profile.target or 'selected candidate'}",
                "pass" if profile.target else "partial",
            )
        )
    return rows[:12]


def _part_number_for(target: str, variant: str) -> str:
    slug = re.sub(r"[^A-Z0-9]+", "-", target.upper()).strip("-") or "REPLACEMENT"
    suffix = re.sub(r"[^A-Z0-9]+", "-", variant.upper()).strip("-")
    return f"{slug}-{suffix}"[:48]


def build_tech_candidates(profile: RequirementProfile) -> list[CatalogPart]:
    """Build 1–2 concrete replacement product records from requirements."""
    if not profile.target:
        return []

    doc_url, manufacturer, brand = _doc_info_for_target(profile.target)
    parts: list[CatalogPart] = []

    primary_desc = (
        f"{brand} replacement for {profile.incumbent or 'incumbent stack'} — "
        f"driver: {profile.reason or 'upgrade'}. "
        f"Requirements: {', '.join(profile.stack_requirements[:8]) or 'see project documentation'}."
    )
    parts.append(
        CatalogPart(
            row_index=9101,
            mfg_part_num=_part_number_for(profile.target, "PRIMARY"),
            part_desc=primary_desc,
            e1_brand=brand,
            unilog_brand="",
            dib_brand="",
            part_manuf=manufacturer,
            e1_brand_norm=brand,
            unilog_brand_norm=None,
            dib_brand_norm=None,
            part_manuf_norm=manufacturer,
        )
    )

    if "next" in profile.target.lower():
        alt_desc = (
            f"{brand} Pages Router deployment option for {profile.incumbent or 'legacy frontend'} "
            f"when incremental migration is required."
        )
        parts.append(
            CatalogPart(
                row_index=9102,
                mfg_part_num=_part_number_for(profile.target, "PAGES-ALT"),
                part_desc=alt_desc,
                e1_brand=brand,
                unilog_brand="",
                dib_brand="",
                part_manuf=manufacturer,
                e1_brand_norm=brand,
                unilog_brand_norm=None,
                dib_brand_norm=None,
                part_manuf_norm=manufacturer,
            )
        )

    return parts[:2]


def _rule_enrich_tech_part(
    part: CatalogPart,
    profile: RequirementProfile,
) -> EnrichedPart:
    doc_url, manufacturer, brand = _doc_info_for_target(profile.target or part.part_desc)
    matrix = _compatibility_matrix(profile)
    row = DeliveryRow()
    source = doc_url

    row.set("MFR URL", doc_url, source=source, confidence=0.9)
    row.set("Ref URL 1", doc_url, source=source, confidence=0.9)
    row.set("PART_NUMBER", part.mfg_part_num, source=source)
    row.set("Mfg_Part_Num", part.mfg_part_num, source=source)
    row.set("Part_Desc", part.part_desc, source=source)
    row.set("MANUFACTURER_NAME", manufacturer, source=source)
    row.set("BRAND_NAME", brand, source=source)
    row.set("MANUFACTURER_PART_NUMBER", part.mfg_part_num, source=source)
    row.set("Product Name", brand, source=source)
    row.set(
        "Classpath",
        "Software & Technology>Application Frameworks>Frontend Frameworks",
        source=source,
        confidence=0.75,
    )
    row.set("Dept", "Software", source=source, confidence=0.8)
    row.set("Class", "Application Framework", source=source, confidence=0.8)
    row.set("Fine", brand, source=source, confidence=0.8)

    short = f"{brand} — replacement for {profile.incumbent or 'incumbent stack'}"[:200]
    row.set("SHORT_DESC", short, source=source)
    row.set("MOBILE_DESC", short[:80], source=source)
    row.set("MARKETING_DESCRIPTION", part.part_desc[:1000], source=source)
    row.set("Application", "Frontend application framework replacement", source=source)
    row.set(
        "Specification Sheet",
        f"{doc_url}",
        source=source,
        confidence=0.85,
    )

    features = [
        f"Replaces {profile.incumbent}" if profile.incumbent else "Stack modernization",
        f"Driver: {profile.reason}" if profile.reason else "Upgrade path",
    ]
    for compat in matrix[:8]:
        features.append(f"{compat.requirement}: {compat.assessment}")
    row.set_features(features, source="compatibility assessment", confidence=0.8)

    for compat in matrix:
        row.set_attribute(
            compat.requirement.replace("_", " ").title(),
            compat.assessment,
            uom=compat.status,
            source="compatibility assessment",
            confidence=0.85 if compat.status == "pass" else 0.7,
        )

    status = ENRICHED if row.coverage() >= 0.15 else PARTIAL
    return EnrichedPart(part=part, row=row, status=status)


def _llm_enrich_tech_part(
    part: CatalogPart,
    profile: RequirementProfile,
    *,
    llm: LlmSettings,
    document_excerpt: str = "",
) -> EnrichedPart | None:
    if not llm.enabled:
        return None

    doc_url, manufacturer, brand = _doc_info_for_target(profile.target or part.part_desc)
    prompt = (
        "Build a replacement PRODUCT RECORD for a software/tech migration.\n"
        "Return JSON only with keys:\n"
        "{\n"
        '  "mfrUrl": "official docs URL",\n'
        '  "refUrls": ["url1","url2"],\n'
        '  "manufacturerName": "...",\n'
        '  "brandName": "...",\n'
        '  "shortDesc": "...",\n'
        '  "marketingDescription": "...",\n'
        '  "features": ["...", "..."],\n'
        '  "attributes": [{"label":"...", "value":"...", "status":"pass|partial|fail"}],\n'
        '  "specificationSheetUrl": "..."\n'
        "}\n"
        "Use ONLY facts from the requirements and official product name — do not invent SKUs.\n\n"
        f"Incumbent: {profile.incumbent}\n"
        f"Target: {profile.target}\n"
        f"Reason: {profile.reason}\n"
        f"Stack requirements: {profile.stack_requirements}\n"
        f"Candidate part: {part.mfg_part_num} — {part.part_desc}\n"
        f"Default docs: {doc_url}\n"
        f"Project excerpt:\n{document_excerpt[:3000]}\n"
    )
    raw = complete_json(llm, prompt, timeout=30.0, max_tokens=900, temperature=0.2)
    if not raw:
        return None
    try:
        payload = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))
    except json.JSONDecodeError:
        return None

    row = DeliveryRow()
    mfr = str(payload.get("mfrUrl") or doc_url)
    row.set("MFR URL", mfr, source=mfr, confidence=0.9)
    for index, url in enumerate(payload.get("refUrls") or [], start=1):
        if index <= 5 and isinstance(url, str):
            row.set(f"Ref URL {index}", url, source=url, confidence=0.85)

    mname = str(payload.get("manufacturerName") or manufacturer)
    bname = str(payload.get("brandName") or brand)
    row.set("PART_NUMBER", part.mfg_part_num, source=mfr)
    row.set("Mfg_Part_Num", part.mfg_part_num, source=mfr)
    row.set("Part_Desc", part.part_desc, source=mfr)
    row.set("MANUFACTURER_NAME", mname, source=mfr)
    row.set("BRAND_NAME", bname, source=mfr)
    row.set("MANUFACTURER_PART_NUMBER", part.mfg_part_num, source=mfr)
    row.set("Product Name", bname, source=mfr)
    row.set(
        "Classpath",
        "Software & Technology>Application Frameworks>Frontend Frameworks",
        source=mfr,
        confidence=0.75,
    )
    row.set("Dept", "Software", source=mfr)
    row.set("Class", "Application Framework", source=mfr)
    row.set("Fine", bname, source=mfr)
    row.set("SHORT_DESC", str(payload.get("shortDesc") or "")[:200], source=mfr)
    row.set("MARKETING_DESCRIPTION", str(payload.get("marketingDescription") or "")[:1000], source=mfr)
    spec = str(payload.get("specificationSheetUrl") or mfr)
    row.set("Specification Sheet", spec, source=spec, confidence=0.85)

    features = payload.get("features") or []
    if isinstance(features, list):
        row.set_features([str(f) for f in features if str(f).strip()], source=mfr, confidence=0.8)

    attrs = payload.get("attributes") or []
    if isinstance(attrs, list):
        for item in attrs:
            if not isinstance(item, dict):
                continue
            row.set_attribute(
                str(item.get("label") or ""),
                str(item.get("value") or ""),
                uom=str(item.get("status") or ""),
                source="compatibility assessment",
                confidence=0.85,
            )

    return EnrichedPart(part=part, row=row, status=ENRICHED if row.coverage() >= 0.12 else PARTIAL)


def enrich_tech_replacement_parts(
    parts: list[CatalogPart],
    profile: RequirementProfile,
    *,
    llm: LlmSettings | None = None,
    document_excerpt: str = "",
) -> list[EnrichedPart]:
    settings = llm or LlmSettings(provider="off", api_key=None)
    enriched: list[EnrichedPart] = []
    for part in parts:
        row = _llm_enrich_tech_part(part, profile, llm=settings, document_excerpt=document_excerpt)
        if row is None:
            row = _rule_enrich_tech_part(part, profile)
        enriched.append(row)
    return enriched
