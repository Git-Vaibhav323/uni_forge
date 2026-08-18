"""Canonical manufacturer and brand names.

The UniCat manufacturer/brand workbook (27,000+ approved rows with exact legal
casing, suffixes and ® / ™) is not in this repo. This table covers the 76
distinct `Part_Manuf` values in the 1,000-row input file, which is what the
pipeline actually has to resolve, and is structured so a real workbook can
replace it wholesale via `loader.py`.

Two jobs:

* **Canonicalise** a messy supplier string — `Phillips Lighting (5831)`,
  `Black & Decker/dewlt (2585)` — to an approved `MANUFACTURER_NAME` and its
  paired `BRAND_NAME`. Note `Phillips` in the feed is the misspelled form of
  the lighting maker `Signify` sells as `Philips®`; the feed's own `DIB_Brand`
  column agrees, which is why that mapping is safe to make.
* **Supply the manufacturer's own domain**, so `sources.py` can honour the
  sourcing rule (manufacturer sites only, never marketplaces).

A distributor is not a manufacturer. `Boise Cascade`, `Parksite`, `U S Lumber`
and `Appliance Dealers Cooperative` are wholesalers that appear in the
`Part_Manuf` column; they are flagged `is_distributor` so the pipeline knows
the real manufacturer must come from the description instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Manufacturer:
    """One approved manufacturer, with its paired brand and own domain."""

    name: str
    brand: str | None = None
    domain: str | None = None
    # True when this row is a distributor/co-op, not the maker of the goods.
    is_distributor: bool = False


# Feed spelling (casefolded, vendor code already stripped) → canonical row.
_MANUFACTURERS: tuple[tuple[str, Manufacturer], ...] = (
    # -- lighting ----------------------------------------------------------
    ("phillips lighting", Manufacturer("Signify North America Corporation", "Philips®", "usa.lighting.philips.com")),
    ("philips lighting", Manufacturer("Signify North America Corporation", "Philips®", "usa.lighting.philips.com")),
    ("kichler lighting", Manufacturer("Kichler Lighting LLC", "Kichler®", "kichler.com")),
    ("satco prod inc", Manufacturer("Satco Products, Inc.", "Satco®", "satco.com")),
    ("cooper lighting", Manufacturer("Cooper Lighting Solutions", "Cooper Lighting", "cooperlighting.com")),
    ("lithonia lighting", Manufacturer("Acuity Brands Lighting, Inc.", "Lithonia Lighting®", "lithonia.com")),
    ("feit electric", Manufacturer("Feit Electric Company, Inc.", "Feit Electric®", "feit.com")),
    ("hunter fan co", Manufacturer("Hunter Fan Company", "Hunter®", "hunterfan.com")),
    ("maxsa innovations", Manufacturer("MAXSA Innovations, LLC", "MAXSA®", "maxsainnovations.com")),
    ("keystone", Manufacturer("Keystone Technologies, LLC", "Keystone", "keystonetech.com")),
    # -- tools -------------------------------------------------------------
    ("milwaukee accessory", Manufacturer("Milwaukee Electric Tool Corporation", "Milwaukee®", "milwaukeetool.com")),
    ("milwaukee electric tool", Manufacturer("Milwaukee Electric Tool Corporation", "Milwaukee®", "milwaukeetool.com")),
    ("black & decker/dewlt", Manufacturer("Stanley Black & Decker, Inc.", "DEWALT®", "dewalt.com")),
    ("black & decker", Manufacturer("Stanley Black & Decker, Inc.", "DEWALT®", "dewalt.com")),
    ("freud inc", Manufacturer("Freud America, Inc.", "Diablo®", "diablotools.com")),
    ("makita usa inc", Manufacturer("Makita U.S.A., Inc.", "Makita®", "makitatools.com")),
    ("festool usa", Manufacturer("Festool USA", "Festool®", "festoolusa.com")),
    ("robt bosch tool corp", Manufacturer("Robert Bosch Tool Corporation", "Bosch®", "boschtools.com")),
    ("kreg tool company", Manufacturer("Kreg Tool Company", "Kreg®", "kregtool.com")),
    ("saw stop llc", Manufacturer("SawStop, LLC", "SawStop®", "sawstop.com")),
    ("oliver machinery company", Manufacturer("Oliver Machinery Company", "Oliver®", "olivermachinery.net")),
    ("jpw industries", Manufacturer("JPW Industries, Inc.", "JET®", "jettools.com")),
    ("woodstock intl", Manufacturer("Woodstock International, Inc.", "Grizzly®", "grizzly.com")),
    ("king canada inc", Manufacturer("King Canada Inc.", "King Canada®", "kingcanada.com")),
    ("woodpeckers inc", Manufacturer("Woodpeckers, LLC", "Woodpeckers®", "woodpeck.com")),
    ("whiteside machine & repair co", Manufacturer("Whiteside Machine Company", "Whiteside®", "whitesiderouterbits.com")),
    ("cmt usa inc", Manufacturer("CMT USA, Inc.", "CMT®", "cmtorangetools.com")),
    ("wera tools na inc", Manufacturer("Wera Tools North America", "Wera®", "wera.de")),
    ("vessel tools usa inc", Manufacturer("Vessel Tools USA, Inc.", "Vessel®", "vesseltools.com")),
    ("bow products", Manufacturer("Bow Products, LLC", "Bow Products®", "bowproducts.com")),
    ("marshalltown trowel", Manufacturer("Marshalltown Company", "Marshalltown®", "marshalltown.com")),
    ("malco prod", Manufacturer("Malco Products, SBC", "Malco®", "malcoproducts.com")),
    ("streamlight", Manufacturer("Streamlight, Inc.", "Streamlight®", "streamlight.com")),
    ("tech gear 5.7 inc", Manufacturer("Tech Gear 5.7, Inc.", "Tech Gear", None)),
    # -- abrasives ---------------------------------------------------------
    ("3 m co", Manufacturer("3M Company", "3M™", "3m.com")),
    ("3m co", Manufacturer("3M Company", "3M™", "3m.com")),
    ("mirka abrasives inc", Manufacturer("Mirka USA, Inc.", "Mirka®", "mirka.com")),
    # -- fasteners and hardware -------------------------------------------
    ("senco products inc", Manufacturer("SENCO Brands, Inc.", "SENCO®", "senco.com")),
    ("national nail corp", Manufacturer("National Nail Corp.", "CAMO®", "nationalnail.com")),
    ("prebena", Manufacturer("PREBENA Wilfried Bornemann GmbH & Co. KG", "PREBENA®", "prebena.de")),
    ("hager hinge co", Manufacturer("Hager Companies", "Hager®", "hagerco.com")),
    ("premier metals", Manufacturer("Premier Metals", "Premier Metals", None)),
    ("metalmark industrial inc", Manufacturer("Metalmark Industrial, Inc.", "Metalmark", None)),
    ("a j manufacturing inc", Manufacturer("A.J. Manufacturing, Inc.", "AJ Manufacturing", None)),
    # -- electrical --------------------------------------------------------
    ("southwire/g turner", Manufacturer("Southwire Company, LLC", "Southwire®", "southwire.com")),
    ("leviton mfg co", Manufacturer("Leviton Manufacturing Co., Inc.", "Leviton®", "leviton.com")),
    ("square d con prod dv", Manufacturer("Schneider Electric USA, Inc.", "Square D®", "se.com")),
    ("prime wire & cable", Manufacturer("Prime Wire & Cable, Inc.", "Prime®", "primewireandcable.com")),
    ("thomas & betts", Manufacturer("ABB Installation Products Inc.", "Thomas & Betts®", "tnb.com")),
    ("cooper wiring devices", Manufacturer("Eaton Corporation", "Eaton®", "eaton.com")),
    ("fenton bros electric inc", Manufacturer("Fenton Bros Electric, Inc.", "Fenton Bros", None)),
    ("millertech energy solutions", Manufacturer("MillerTech Energy Solutions", "MillerTech®", "millertechenergy.com")),
    ("first alert - b r k brands", Manufacturer("BRK Brands, Inc.", "First Alert®", "firstalert.com")),
    ("ohio firewatch protection inc", Manufacturer("Ohio Firewatch Protection, Inc.", "Ohio Firewatch", None)),
    # -- building products -------------------------------------------------
    ("united window & door manufacturing", Manufacturer("United Window & Door Manufacturing, Inc.", "United Window & Door®", "unitedwindows.com")),
    ("provia", Manufacturer("ProVia, LLC", "ProVia®", "provia.com")),
    ("velux america inc", Manufacturer("VELUX America LLC", "VELUX®", "veluxusa.com")),
    ("certainteed gypsum", Manufacturer("CertainTeed LLC", "CertainTeed®", "certainteed.com")),
    ("huber eng wood llc", Manufacturer("Huber Engineered Woods LLC", "ZIP System®", "huberwood.com")),
    ("emseal joint systems ltd", Manufacturer("EMSEAL Joint Systems, Ltd.", "EMSEAL®", "emseal.com")),
    ("rees cast stone company", Manufacturer("Rees Cast Stone Company", "Rees Cast Stone", None)),
    ("u s tape company", Manufacturer("U.S. Tape Company, Inc.", "U.S. Tape", None)),
    ("acg brands", Manufacturer("ACG Brands, Inc.", "ACG", None)),
    # -- safety ------------------------------------------------------------
    ("edge eyewear inc", Manufacturer("Edge Eyewear, Inc.", "Edge Eyewear®", "edgeeyewear.com")),
    # -- distributors, not manufacturers ----------------------------------
    ("boise cascade building materials", Manufacturer("Boise Cascade Building Materials", None, None, is_distributor=True)),
    ("parksite", Manufacturer("Parksite, Inc.", None, None, is_distributor=True)),
    ("u s lumber", Manufacturer("U.S. LBM Holdings, LLC", None, None, is_distributor=True)),
    ("westwood lumber sales", Manufacturer("Westwood Lumber Sales", None, None, is_distributor=True)),
    ("appliance dealers cooperative", Manufacturer("Appliance Dealers Cooperative, Inc.", None, None, is_distributor=True)),
    ("palmer donavin mfg company", Manufacturer("The Palmer-Donavin Manufacturing Company", None, None, is_distributor=True)),
    ("jam industrial supply llc", Manufacturer("Jam Industrial Supply, LLC", None, None, is_distributor=True)),
    ("v & v appliance parts inc", Manufacturer("V & V Appliance Parts, Inc.", None, None, is_distributor=True)),
)

_BY_KEY: dict[str, Manufacturer] = {key: value for key, value in _MANUFACTURERS}


# Brands that appear inside `Part_Desc` when every brand column is a
# placeholder. Moved here from `brand_evaluator.py` so there is one brand list,
# not two. Order matters — longer, more specific names first.
_DESC_BRAND_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern, re.I), brand)
    for pattern, brand in (
        (r"\bTIMBERTECH\b", "TimberTech®"),
        (r"\bJAMES ?HARDIE\b|\bHardie(?:Panel|Plank|Backer|Trim)\b", "James Hardie®"),
        (r"\bLP ?SMARTSIDE\b", "LP® SmartSide®"),
        (r"\bUnited Window\b", "United Window & Door®"),
        (r"\bSpeed Queen\b", "Speed Queen®"),
        (r"\bKitchen ?Aid\b", "KitchenAid®"),
        (r"\bFeit\b", "Feit Electric®"),
        (r"\bPROVIA\b", "ProVia®"),
        (r"\bVelux\b", "VELUX®"),
        (r"\bDiablo\b", "Diablo®"),
        (r"\bMilw(?:aukee)?\b", "Milwaukee®"),
        (r"\bDEWALT\b|\bDewalt\b", "DEWALT®"),
        (r"\bMakita\b", "Makita®"),
        (r"\bFestool\b", "Festool®"),
        (r"\bKichler\b", "Kichler®"),
        (r"\bSatco\b", "Satco®"),
        (r"\bGrizzly\b", "Grizzly®"),
        (r"\bAzek\b", "AZEK®"),
        (r"\bTREX\b|\bTrex\b", "Trex®"),
        (r"\bAbranet\b|\bMirka\b", "Mirka®"),
        (r"\bCubitron\b|\bStikit\b|\b3M\b", "3M™"),
        (r"\bPhilips\b|\bPhillips Lighting\b", "Philips®"),
        (r"\bLeviton\b", "Leviton®"),
        (r"\bSouthwire\b", "Southwire®"),
        (r"\bBosch\b", "Bosch®"),
        (r"\bKreg\b", "Kreg®"),
        (r"\bHunter\b", "Hunter®"),
        (r"\bWhirlpool\b", "Whirlpool®"),
        (r"\bFrigidaire\b", "FRIGIDAIRE®"),
        (r"\bLG\b", "LG®"),
        (r"\bSamsung\b", "Samsung®"),
        (r"\bBroan\b", "Broan®"),
        (r"\bGE\b", "GE®"),
    )
)

# Brands whose maker we know, so a description hint can also fill
# MANUFACTURER_NAME. Keyed on the canonical brand string above.
_BRAND_TO_MANUFACTURER: dict[str, Manufacturer] = {
    "Trex®": Manufacturer("Trex Company, Inc.", "Trex®", "trex.com"),
    "TimberTech®": Manufacturer("AZEK Building Products, Inc.", "TimberTech®", "timbertech.com"),
    "AZEK®": Manufacturer("AZEK Building Products, Inc.", "AZEK®", "azekexteriors.com"),
    "James Hardie®": Manufacturer("James Hardie Building Products Inc.", "James Hardie®", "jameshardie.com"),
    "LP® SmartSide®": Manufacturer("Louisiana-Pacific Corporation", "LP® SmartSide®", "lpcorp.com"),
    "Speed Queen®": Manufacturer("Alliance Laundry Systems LLC", "Speed Queen®", "speedqueen.com"),
    "KitchenAid®": Manufacturer("Whirlpool Corporation", "KitchenAid®", "kitchenaid.com"),
    "Whirlpool®": Manufacturer("Whirlpool Corporation", "Whirlpool®", "whirlpool.com"),
    "FRIGIDAIRE®": Manufacturer("Electrolux Home Products, Inc.", "FRIGIDAIRE®", "frigidaire.com"),
    "LG®": Manufacturer("LG Electronics U.S.A., Inc.", "LG®", "lg.com"),
    "Samsung®": Manufacturer("Samsung Electronics America, Inc.", "Samsung®", "samsung.com"),
    "GE®": Manufacturer("GE Appliances", "GE®", "geappliances.com"),
    "Broan®": Manufacturer("Broan-NuTone LLC", "Broan®", "broan-nutone.com"),
    "Diablo®": Manufacturer("Freud America, Inc.", "Diablo®", "diablotools.com"),
    "Milwaukee®": Manufacturer("Milwaukee Electric Tool Corporation", "Milwaukee®", "milwaukeetool.com"),
    "DEWALT®": Manufacturer("Stanley Black & Decker, Inc.", "DEWALT®", "dewalt.com"),
    "Makita®": Manufacturer("Makita U.S.A., Inc.", "Makita®", "makitatools.com"),
    "Festool®": Manufacturer("Festool USA", "Festool®", "festoolusa.com"),
    "Kichler®": Manufacturer("Kichler Lighting LLC", "Kichler®", "kichler.com"),
    "Satco®": Manufacturer("Satco Products, Inc.", "Satco®", "satco.com"),
    "Philips®": Manufacturer("Signify North America Corporation", "Philips®", "usa.lighting.philips.com"),
    "3M™": Manufacturer("3M Company", "3M™", "3m.com"),
    "Mirka®": Manufacturer("Mirka USA, Inc.", "Mirka®", "mirka.com"),
    "Grizzly®": Manufacturer("Woodstock International, Inc.", "Grizzly®", "grizzly.com"),
    "Leviton®": Manufacturer("Leviton Manufacturing Co., Inc.", "Leviton®", "leviton.com"),
    "Southwire®": Manufacturer("Southwire Company, LLC", "Southwire®", "southwire.com"),
    "Bosch®": Manufacturer("Robert Bosch Tool Corporation", "Bosch®", "boschtools.com"),
    "Kreg®": Manufacturer("Kreg Tool Company", "Kreg®", "kregtool.com"),
    "Hunter®": Manufacturer("Hunter Fan Company", "Hunter®", "hunterfan.com"),
    "Feit Electric®": Manufacturer("Feit Electric Company, Inc.", "Feit Electric®", "feit.com"),
    "ProVia®": Manufacturer("ProVia, LLC", "ProVia®", "provia.com"),
    "VELUX®": Manufacturer("VELUX America LLC", "VELUX®", "veluxusa.com"),
    "United Window & Door®": Manufacturer(
        "United Window & Door Manufacturing, Inc.", "United Window & Door®", "unitedwindows.com"
    ),
}

# Appliance model numbers encode their brand in the leading letters — the
# manufacturer's own numbering scheme, not a guess. This is the only signal
# available on rows like `PDSH4816AF Dishwasher SS - Display Only`, where
# Part_Manuf is a co-op and every brand column is a placeholder.
#
# Scoped to appliances on purpose: three-letter prefixes collide across
# categories (`ADB` is an Amana dishwasher *and* an AZEK deck board), so
# callers must confirm the category before trusting a hit.
_APPLIANCE_MPN_PREFIXES: tuple[tuple[str, str], ...] = (
    # Frigidaire — PDSH/PCFE are the Professional line.
    ("PDSH", "FRIGIDAIRE®"),
    ("PCFE", "FRIGIDAIRE®"),
    ("PDBH", "FRIGIDAIRE®"),
    ("FFID", "FRIGIDAIRE®"),
    ("FGID", "FRIGIDAIRE®"),
    ("FFBD", "FRIGIDAIRE®"),
    ("FFEF", "FRIGIDAIRE®"),
    ("FGGH", "FRIGIDAIRE®"),
    ("FRFG", "FRIGIDAIRE®"),
    ("GCRE", "FRIGIDAIRE®"),
    # Whirlpool
    ("WDTS", "Whirlpool®"),
    ("WDTA", "Whirlpool®"),
    ("WDT", "Whirlpool®"),
    ("WDF", "Whirlpool®"),
    ("WRS", "Whirlpool®"),
    ("WRF", "Whirlpool®"),
    ("WRX", "Whirlpool®"),
    ("WTW", "Whirlpool®"),
    ("WED", "Whirlpool®"),
    ("WFE", "Whirlpool®"),
    ("WFG", "Whirlpool®"),
    ("WMH", "Whirlpool®"),
    # KitchenAid
    ("KDFM", "KitchenAid®"),
    ("KDTM", "KitchenAid®"),
    ("KDT", "KitchenAid®"),
    ("KDF", "KitchenAid®"),
    ("KSES", "KitchenAid®"),
    ("KRFF", "KitchenAid®"),
    ("KMHC", "KitchenAid®"),
    # Maytag
    ("MDB", "Maytag®"),
    ("MVW", "Maytag®"),
    ("MED", "Maytag®"),
    ("MGD", "Maytag®"),
    ("MFI", "Maytag®"),
    # LG
    ("LDPH", "LG®"),
    ("LDFN", "LG®"),
    ("LDTS", "LG®"),
    ("LRFX", "LG®"),
    ("WKE", "LG®"),
    # GE
    ("GDT", "GE®"),
    ("GDF", "GE®"),
    ("GTW", "GE®"),
    ("GFW", "GE®"),
    # Bosch
    ("SHEM", "Bosch®"),
    ("SHPM", "Bosch®"),
    ("SHXM", "Bosch®"),
)

_MAYTAG = Manufacturer("Maytag Corporation", "Maytag®", "maytag.com")
_BRAND_TO_MANUFACTURER["Maytag®"] = _MAYTAG

_VENDOR_CODE_RE = re.compile(r"\s*\([^)]+\)\s*$")


def appliance_brand_from_mpn(mpn: str | None) -> str | None:
    """Brand encoded in an appliance model number, longest prefix first.

    Only meaningful once the row is known to be an appliance — see the note on
    `_APPLIANCE_MPN_PREFIXES` about cross-category prefix collisions.
    """
    text = (mpn or "").strip().upper()
    if len(text) < 4:
        return None
    for prefix, brand in sorted(_APPLIANCE_MPN_PREFIXES, key=lambda p: -len(p[0])):
        if text.startswith(prefix):
            return brand
    return None


def _key(raw: str | None) -> str:
    text = (raw or "").strip()
    text = _VENDOR_CODE_RE.sub("", text).strip()
    return text.casefold()


def resolve_manufacturer(raw: str | None) -> Manufacturer | None:
    """Map a feed `Part_Manuf` string to an approved manufacturer row."""
    key = _key(raw)
    if not key or key == "-":
        return None
    return _BY_KEY.get(key)


def brand_from_description(description: str | None) -> str | None:
    """Canonical brand named inside a part description, if any."""
    text = description or ""
    if not text:
        return None
    for pattern, brand in _DESC_BRAND_PATTERNS:
        if pattern.search(text):
            return brand
    return None


def manufacturer_for_brand(brand: str | None) -> Manufacturer | None:
    """The maker behind a canonical brand — how a distributor row gets fixed."""
    if not brand:
        return None
    return _BRAND_TO_MANUFACTURER.get(brand)


def canonical_brand(raw: str | None) -> str | None:
    """Normalise a brand column value (`TREX` → `Trex®`) when it is known."""
    text = (raw or "").strip()
    if not text:
        return None
    for pattern, brand in _DESC_BRAND_PATTERNS:
        if pattern.fullmatch(text) or pattern.search(text):
            return brand
    return text


def known_domain(manufacturer: Manufacturer | None) -> str | None:
    if manufacturer is None or manufacturer.is_distributor:
        return None
    return manufacturer.domain
