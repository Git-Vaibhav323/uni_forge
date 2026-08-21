"""Find and verify the manufacturer's own page for a part.

The content guidelines are explicit that product data must come from the
manufacturer's own site or documentation, and that marketplaces and distributor
sites are excluded. This module is the only place in the pipeline that reaches
the network, and it enforces both halves of that rule:

* **Manufacturer hosts only.** A candidate URL must sit on the domain the
  approved manufacturer list gives for that brand, and must not be on the
  marketplace/distributor deny list — checked after redirects too, since a
  manufacturer link that lands on Amazon is an Amazon citation.
* **Verified or withheld.** A URL is only emitted after a fetch confirms the
  page exists and mentions the part number. A plausible URL that 404s is worse
  than an empty cell, so an unverified guess is never written.

Off by default. Verifying a thousand rows means a thousand HTTP requests, which
is not something a bulk enrich should do behind the user's back.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import quote, urlparse

logger = logging.getLogger(__name__)

# Not manufacturers. A page here can never be a citation, however good it looks.
EXCLUDED_HOSTS: frozenset[str] = frozenset(
    {
        "amazon.com",
        "ebay.com",
        "walmart.com",
        "homedepot.com",
        "lowes.com",
        "alibaba.com",
        "aliexpress.com",
        "wayfair.com",
        "grainger.com",
        "zoro.com",
        "globalindustrial.com",
        "acmetools.com",
        "toolnut.com",
        "build.com",
        "ferguson.com",
        "supplyhouse.com",
        "menards.com",
        "target.com",
        "costco.com",
        "google.com",
        "bing.com",
    }
)

# Where manufacturers usually put a product page, given a part number.
_URL_TEMPLATES: tuple[str, ...] = (
    "https://www.{domain}/p/{mpn}",
    "https://www.{domain}/product/{mpn}",
    "https://www.{domain}/products/{mpn}",
    "https://{domain}/p/{mpn}",
    "https://{domain}/product/{mpn}",
)


@dataclass(frozen=True)
class SourceResult:
    """A verified product page, or the reason there isn't one."""

    url: str | None = None
    reason: str = ""
    checked: tuple[str, ...] = ()
    # True when verification could not run *at all* — a misconfigured or
    # unimplemented fetch provider, not a fact about this part. Kept separate
    # because "we looked and this part has no page" and "we never looked"
    # are different claims, and collapsing them is how a broken provider
    # silently produced a thousand empty `MFR URL` cells.
    misconfigured: bool = False

    @property
    def found(self) -> bool:
        return bool(self.url)


def _root_domain(host: str) -> str:
    parts = (host or "").lower().strip(".").split(".")
    if len(parts) < 2:
        return host.lower()
    return ".".join(parts[-2:])


def is_manufacturer_host(url: str, domain: str) -> bool:
    """True when `url` sits on the manufacturer's own domain and not a reseller."""
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return False
    if not host:
        return False

    root = _root_domain(host)
    if root in EXCLUDED_HOSTS:
        return False
    return root == _root_domain(domain)


def candidate_urls(domain: str, mpn: str) -> list[str]:
    """Plausible product-page URLs for a part on a manufacturer's domain."""
    if not domain or not mpn:
        return []
    safe_mpn = quote(mpn.strip(), safe="")
    return [
        template.format(domain=domain.strip("/"), mpn=safe_mpn)
        for template in _URL_TEMPLATES
    ]


def _mentions_part(text: str, mpn: str) -> bool:
    """The page has to actually be about this part."""
    if not text or not mpn:
        return False
    pattern = re.escape(mpn.strip())
    return re.search(pattern, text, re.I) is not None


def verify_product_page(
    domain: str | None,
    mpn: str | None,
    *,
    fetch=None,
    max_attempts: int = 3,
) -> SourceResult:
    """Try the candidate URLs and return the first that proves itself.

    `fetch` defaults to the file-service web fetcher, which already validates
    the URL and refuses private hosts. Injecting it keeps this module testable
    without a network.
    """
    if not domain:
        return SourceResult(reason="no manufacturer domain on file")
    if not mpn:
        return SourceResult(reason="no manufacturer part number to look up")

    if fetch is None:  # pragma: no cover - exercised via the injected fetcher
        from services.file_service.web_fetch import fetch_web_page

        fetch = fetch_web_page

    checked: list[str] = []
    for url in candidate_urls(domain, mpn)[:max_attempts]:
        checked.append(url)
        try:
            text, final_url = fetch(url)
        except Exception as exc:
            # 501 means the configured provider is not implemented (Apify) or
            # is missing credentials — the fetcher failing, not the page
            # missing. Every URL answers that way, so retrying the remaining
            # candidates cannot help, and calling it "no page found" would
            # state something about a part that was never checked.
            # 502 (timeout, non-HTML, connection refused) is a real attempt at
            # a real URL and still counts as a miss, so it falls through.
            status = getattr(exc, "status_code", None)
            if status == 501:
                logger.warning("Source verification unavailable: %s", exc)
                return SourceResult(
                    reason=f"source verification unavailable: {exc}",
                    checked=tuple(checked),
                    misconfigured=True,
                )
            logger.debug("Source check failed for %s: %s", url, exc)
            continue

        # A redirect onto a marketplace is a marketplace citation, so the
        # host check has to run against where we actually landed.
        if not is_manufacturer_host(final_url, domain):
            logger.debug("Rejected %s — not on the manufacturer's domain", final_url)
            continue
        if not _mentions_part(text, mpn):
            logger.debug("Rejected %s — page does not mention %s", final_url, mpn)
            continue

        return SourceResult(url=final_url, checked=tuple(checked))

    return SourceResult(
        reason=(
            f"no page on {domain} could be verified for {mpn}"
            if checked
            else "no candidate URL could be built"
        ),
        checked=tuple(checked),
    )
