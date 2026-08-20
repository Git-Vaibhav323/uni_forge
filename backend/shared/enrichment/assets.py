"""Name the digital assets a delivered row points at.

The asset columns in the delivery format are not measurements — they are the
filenames the content team's DAM will hold for this part, and the ground-truth
rows show the convention exactly:

    FRIGIDAIRE® + PDSH4816AF  →  FRIGIDAIRE_PDSH4816AF.jpg
                                 FRIGIDAIRE_PDSH4816AF_Specification_Sheet.pdf
    Whirlpool®  + WDTS7024RZ  →  Whirlpool_WDTS7024RZ.jpg
                                 Whirlpool_WDTS7024RZ_Specification_Sheet.pdf

So a name here is *derived*, the way `Classpath` is derived — it restates two
values the row already carries under an agreed naming rule. That is a different
act from claiming a measurement nobody read, which is what `context.md` forbids,
and the two are kept apart by provenance: every name below is written with
source ``assets.convention`` and a confidence that marks it as unverified.

Two columns the ground truth fills are deliberately *not* produced here:

* ``Alternate Image 1..4`` — the Frigidaire row has four and the Whirlpool row
  has none. How many alternates exist is a fact about the DAM, not something
  the convention can derive, so guessing a count would invent files.
* ``Actual Image (Yes/No)`` — that answers whether the image is a real photo of
  the part rather than a rendering or a line drawing. Nobody here has opened
  the image, so there is no honest answer to give.
"""

from __future__ import annotations

import re

# The name is unverified by construction: it says where the asset should live,
# not that anyone has confirmed it is there.
CONVENTION_CONFIDENCE = 0.5

# `-` and `.` are legal in a filename and carry meaning inside a part number,
# so they survive; anything else that is not a word character is dropped rather
# than converted, which is what turns `FRIGIDAIRE®` into `FRIGIDAIRE` and not
# `FRIGIDAIRE_`. Whitespace becomes the separator.
_UNSAFE = re.compile(r"[^\w.\- ]+")
_SPACES = re.compile(r"[\s_]+")


def slug(text: str | None) -> str:
    """`'FRIGIDAIRE®'` → `'FRIGIDAIRE'`, `'Freud America, Inc.'` → `'Freud_America_Inc'`.

    A part number keeps its own punctuation: `3MABR-7100075678` stays intact,
    because rewriting it would point the row at a file nobody named that.
    """
    cleaned = _UNSAFE.sub("", (text or "").strip())
    return _SPACES.sub("_", cleaned).strip("_.-")


def asset_names(brand: str | None, mpn: str | None) -> dict[str, str]:
    """The asset filenames this row's brand and part number imply.

    Empty when either half is missing — a name built from a blank brand would
    collide across every unbranded row in the feed.
    """
    brand_slug, mpn_slug = slug(brand), slug(mpn)
    if not brand_slug or not mpn_slug:
        return {}

    stem = f"{brand_slug}_{mpn_slug}"
    return {
        "Product Image": f"{stem}.jpg",
        "Specification Sheet": f"{stem}_Specification_Sheet.pdf",
    }
