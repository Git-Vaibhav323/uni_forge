"""Product taxonomy — `Dept > Class > Fine`, classpath, and attribute order.

Seeded from the categories actually present in the 1,000-row input file, plus
the two ground-truth delivery rows (which fix the dishwasher attribute
sequence exactly). Each category owns:

* the four classification columns,
* an item type — the noun the description builders use,
* keyword triggers for rule-based classification,
* the attribute order for its `ATTRIBUTE_LABEL n` block.

Attribute order is a property of the *category*, not the product: the
ground-truth rows keep `Model` in sequence with an empty value rather than
closing the gap. So this list is the printing order, and a label with no value
still claims its slot.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Category:
    id: str
    dept: str
    class_name: str
    fine: str
    classpath: str
    item_type: str
    # Case-insensitive triggers. First category with a hit wins, so order in
    # CATEGORIES matters — specific before general.
    keywords: tuple[str, ...]
    attribute_order: tuple[str, ...] = ()
    # Negative triggers: a hit here disqualifies the category outright.
    excludes: tuple[str, ...] = ()


# Attribute sequences shared by several categories.
_APPLIANCE_ATTRS: tuple[str, ...] = (
    "Series",
    "Model",
    "Number of Wash Cycles",
    "Voltage Rating",
    "Amperage Rating",
    "Mounting Type",
    "Plug Type",
    "Size",
    "Depth With Door Open",
    "Minimum Height",
    "Maximum Height",
    "Sound Level",
    "Material",
    "Color",
    "Additional Information",
)

_LAMP_ATTRS: tuple[str, ...] = (
    "Series",
    "Lamp Type",
    "Bulb Shape",
    "Base Type",
    "Wattage",
    "Equivalent Wattage",
    "Color Temperature",
    "Lumens",
    "Voltage Rating",
    "Dimmable",
    "Number of Lamps",
    "Material",
    "Color",
    "Additional Information",
)

_LUMINAIRE_ATTRS: tuple[str, ...] = (
    "Series",
    "Fixture Type",
    "Mounting Type",
    "Number of Lights",
    "Lamp Type",
    "Wattage",
    "Color Temperature",
    "Voltage Rating",
    "Size",
    "Material",
    "Finish",
    "Color",
    "Additional Information",
)

_ABRASIVE_ATTRS: tuple[str, ...] = (
    "Series",
    "Abrasive Type",
    "Grit",
    "Size",
    "Diameter",
    "Arbor Size",
    "Thickness",
    "Backing Material",
    "Material",
    "Application",
    "Quantity per Package",
    "Additional Information",
)

_TOOL_ATTRS: tuple[str, ...] = (
    "Series",
    "Tool Type",
    "Power Source",
    "Voltage Rating",
    "Amperage Rating",
    "Battery Capacity",
    "Speed",
    "Horsepower",
    "Phase",
    "Chuck Size",
    "Drive Size",
    "Material",
    "Color",
    "Additional Information",
)

_DECKING_ATTRS: tuple[str, ...] = (
    "Series",
    "Collection",
    "Product Type",
    "Nominal Size",
    "Length",
    "Edge Profile",
    "Color",
    "Material",
    "Surface Texture",
    "Additional Information",
)

_WIRE_ATTRS: tuple[str, ...] = (
    "Series",
    "Conductor Size",
    "Number of Conductors",
    "Cable Type",
    "Conductor Material",
    "Insulation Material",
    "Voltage Rating",
    "Amperage Rating",
    "Length",
    "Color",
    "Additional Information",
)

_BIT_ATTRS: tuple[str, ...] = (
    "Series",
    "Drive Type",
    "Drive Size",
    "Point Size",
    "Shank Type",
    "Overall Length",
    "Material",
    "Quantity per Package",
    "Additional Information",
)


CATEGORIES: tuple[Category, ...] = (
    # -- appliances --------------------------------------------------------
    Category(
        id="dishwashers",
        dept="Appliances",
        class_name="Large Appliances",
        fine="Dishwashers",
        classpath="Appliances & Consumer Electronics>Kitchen Appliances>Built-In Dishwashers",
        item_type="Dishwasher",
        keywords=(r"\bdishwasher\b", r"\bdshwshr\b"),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    Category(
        id="ranges",
        dept="Appliances",
        class_name="Large Appliances",
        fine="Ranges",
        classpath="Appliances & Consumer Electronics>Kitchen Appliances>Ranges",
        item_type="Range",
        keywords=(r"\brange\b", r"\bcooktop\b", r"\boven\b", r"\bwall ov\b"),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    Category(
        id="refrigerators",
        dept="Appliances",
        class_name="Large Appliances",
        fine="Refrigerators",
        classpath="Appliances & Consumer Electronics>Kitchen Appliances>Refrigerators",
        item_type="Refrigerator",
        keywords=(r"\bfridge\b", r"\brefrig", r"\bfreezer\b"),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    Category(
        id="washers",
        dept="Appliances",
        class_name="Large Appliances",
        fine="Washers",
        classpath="Appliances & Consumer Electronics>Laundry Appliances>Washers",
        item_type="Washer",
        keywords=(r"\bwasher\b", r"\blaundry center\b"),
        excludes=(r"\bdishwasher\b", r"\bwasher[s]? *,? *flat\b", r"\bflat washer\b"),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    Category(
        id="dryers",
        dept="Appliances",
        class_name="Large Appliances",
        fine="Dryers",
        classpath="Appliances & Consumer Electronics>Laundry Appliances>Dryers",
        item_type="Dryer",
        keywords=(r"\bdryer\b",),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    Category(
        id="microwaves",
        dept="Appliances",
        class_name="Large Appliances",
        fine="Microwaves",
        classpath="Appliances & Consumer Electronics>Kitchen Appliances>Microwaves",
        item_type="Microwave",
        keywords=(r"\bmicrowave\b", r"\bmicro hood\b", r"\bmcrwv\b"),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    Category(
        id="small_appliances",
        dept="Appliances",
        class_name="Small Appliances",
        fine="Countertop Appliances",
        classpath="Appliances & Consumer Electronics>Small Appliances>Countertop Appliances",
        item_type="Countertop Appliance",
        keywords=(
            r"\bcoffee maker\b",
            r"\bespresso\b",
            r"\bbeverage center\b",
            r"\bwine cooler\b",
            r"\bice maker\b",
            r"\btoaster\b",
            r"\bblender\b",
            r"\bmixer\b",
        ),
        attribute_order=_APPLIANCE_ATTRS,
    ),
    # -- lighting ----------------------------------------------------------
    Category(
        id="lamps",
        dept="Electrical",
        class_name="Lighting",
        fine="Lamps and Bulbs",
        classpath="Electrical>Lighting>Light Bulbs",
        item_type="Lamp",
        keywords=(
            r"\bled\b.*\b\d+k\b",
            r"\b(?:par|br|a|ba|bt|mr|t)\d{1,2}\b",
            r"\bbulb\b",
            r"\blamp\b",
            r"\b\d+w\b.*\bled\b",
            r"\bincan(?:descent)?\b",
            r"\bhalogen\b",
            r"\bfluor(?:escent)?\b",
        ),
        excludes=(r"ceiling lt", r"pendant", r"downlight", r"down lt", r"\bfixture\b"),
        attribute_order=_LAMP_ATTRS,
    ),
    Category(
        id="luminaires",
        dept="Electrical",
        class_name="Lighting",
        fine="Light Fixtures",
        classpath="Electrical>Lighting>Light Fixtures",
        item_type="Light Fixture",
        keywords=(
            r"ceiling lt",
            r"ceiling light",
            r"\bpendant\b",
            r"\bdownlight\b",
            r"down lt\b",
            r"bath light",
            r"\bwall lt\b",
            r"ext wall lt",
            r"\bchandelier\b",
            r"\bsconce\b",
            r"\bvanity light\b",
            r"\bfixture\b",
            r"\btrack lt\b",
            r"\bstrip lt\b",
            r"\bstrip light\b",
            r"\bflood lt\b",
            r"\bwrap lt\b",
            r"\bwrap light\b",
            r"\bdown light\b",
            r"\bhighbay\b",
            r"\bhigh bay\b",
            r"\bflat panel\b",
            r"\btroffer\b",
            r"\bundercabinet\b",
            # `65-1222 1' Led Lt Multi CCT` — a luminaire, not a bulb. The
            # bulb categories are all shape-coded (`BA11`, `PAR38`), so a bare
            # `Lt`/`Light` with no shape code belongs here.
            r"\bled lt\b",
            r"\bled light\b",
        ),
        attribute_order=_LUMINAIRE_ATTRS,
    ),
    Category(
        id="ceiling_fans",
        dept="Electrical",
        class_name="Fans and Ventilation",
        fine="Ceiling Fans",
        classpath="Electrical>Fans & Ventilation>Ceiling Fans",
        item_type="Ceiling Fan",
        keywords=(r"ceiling fan", r"\bfan\b.*\bblade\b"),
        attribute_order=_LUMINAIRE_ATTRS,
    ),
    # -- abrasives and cutting --------------------------------------------
    Category(
        id="cutoff_wheels",
        dept="Tools",
        class_name="Power Tool Accessories",
        fine="Cut-Off and Grinding Wheels",
        classpath="Tools & Equipment>Power Tool Accessories>Cut-Off & Grinding Wheels",
        item_type="Cut-Off Wheel",
        keywords=(r"cut off", r"cut-off", r"grinding wheel", r"\bgrind(?:ing)? disc\b"),
        attribute_order=_ABRASIVE_ATTRS,
    ),
    Category(
        id="sanding_abrasives",
        dept="Tools",
        class_name="Power Tool Accessories",
        fine="Sanding Abrasives",
        classpath="Tools & Equipment>Power Tool Accessories>Sanding Abrasives",
        item_type="Sanding Abrasive",
        keywords=(
            r"sanding belt",
            r"sanding disc",
            r"sanding sheet",
            r"\bsandpaper\b",
            r"\babrasive\b",
            r"\babranet\b",
            r"\bstikit\b",
            r"\bcubitron\b",
            r"\bp\d{2,3}\b",
            r"\b\d{2,4}\s*grit\b",
        ),
        attribute_order=_ABRASIVE_ATTRS,
    ),
    Category(
        id="saw_blades",
        dept="Tools",
        class_name="Power Tool Accessories",
        fine="Saw Blades",
        classpath="Tools & Equipment>Power Tool Accessories>Saw Blades",
        item_type="Saw Blade",
        keywords=(r"saw blade", r"\bblade\b", r"\bbandsaw blade\b", r"circular blade"),
        excludes=(r"\bbandsaw\b(?!\s*blade)", r"\bfan\b"),
        attribute_order=_ABRASIVE_ATTRS,
    ),
    Category(
        id="driver_bits",
        dept="Tools",
        class_name="Power Tool Accessories",
        fine="Driver Bits",
        classpath="Tools & Equipment>Power Tool Accessories>Driver Bits",
        item_type="Driver Bit",
        keywords=(r"drive\b.*\bbit\b", r"\bbit\b", r"\bdriver bit\b", r"\bdrill bit\b"),
        attribute_order=_BIT_ATTRS,
    ),
    # -- tools -------------------------------------------------------------
    Category(
        id="batteries_chargers",
        dept="Tools",
        class_name="Power Tool Accessories",
        fine="Batteries and Chargers",
        classpath="Tools & Equipment>Power Tool Accessories>Batteries & Chargers",
        item_type="Battery Charger",
        keywords=(r"\bcharger\b", r"\bbattery\b", r"\bbatt pack\b", r"\b\d+ ?ah\b"),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="stationary_tools",
        dept="Tools",
        class_name="Stationary Power Tools",
        fine="Stationary Power Tools",
        classpath="Tools & Equipment>Power Tools>Stationary Power Tools",
        item_type="Power Tool",
        keywords=(
            r"\bbandsaw\b",
            r"\btable saw\b",
            r"\bdrill press\b",
            r"\bjointer\b",
            r"\bplaner\b",
            r"\blathe\b",
            r"\bspindle sander\b",
            r"\bedge sander\b",
            r"\bdust collector\b",
        ),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="power_tools",
        dept="Tools",
        class_name="Power Tools",
        fine="Portable Power Tools",
        classpath="Tools & Equipment>Power Tools>Portable Power Tools",
        item_type="Power Tool",
        keywords=(
            r"\bimpact driver\b",
            r"\bimpact\b",
            r"\bdrill\b",
            r"\bratchet\b",
            r"\brachet\b",
            r"\bgrinder\b",
            r"\bcircular saw\b",
            r"\bmiter saw\b",
            r"\brecip saw\b",
            r"\bsawzall\b",
            r"\bnailer\b",
            r"\bstapler\b",
            r"\brouter\b",
            r"\bmulti-?tool\b",
            r"\bpolisher\b",
            r"\bstring trimmer\b",
            r"\btrimmer\b",
            r"\bblower\b",
            r"\bgrease gun\b",
            r"\bcordless sander\b",
            r"\bsander\b",
            r"\bvacuum\b",
            r"\bdust extractor\b",
            r"\bheat gun\b",
        ),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="layout_tools",
        dept="Tools",
        class_name="Measuring and Layout",
        fine="Measuring and Layout Tools",
        classpath="Tools & Equipment>Measuring & Layout>Measuring & Layout Tools",
        item_type="Layout Tool",
        keywords=(
            r"\blaser\b",
            r"\btape measure\b",
            r"\bmason line\b",
            r"\bchalk line\b",
            r"\bplumb\b",
            r"\bstud finder\b",
            r"\bmeasuring wheel\b",
            r"\bgauge\b",
        ),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="hand_tools",
        dept="Tools",
        class_name="Hand Tools",
        fine="Hand Tools",
        classpath="Tools & Equipment>Hand Tools>Hand Tools",
        item_type="Hand Tool",
        keywords=(
            r"\bhammer\b",
            r"\bwrench\b",
            r"\bplier",
            r"\bscrewdriver\b",
            r"\bchisel\b",
            r"\bclamp\b",
            r"\bsquare\b",
            r"\blevel\b",
            r"\bknife\b",
            r"\btrowel\b",
            r"\bmechanics set\b",
            r"\bsocket set\b",
        ),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="tool_storage",
        dept="Tools",
        class_name="Tool Storage",
        fine="Tool Storage",
        classpath="Tools & Equipment>Tool Storage>Tool Boxes & Chests",
        item_type="Tool Storage",
        keywords=(
            r"\btool chest\b",
            r"\btool box\b",
            r"\btoolbox\b",
            r"\btool bag\b",
            r"\bpackout\b",
            r"\brolling cabinet\b",
        ),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="workwear",
        dept="Safety",
        class_name="Workwear",
        fine="Workwear and Jobsite Gear",
        classpath="Safety & Security>Workwear>Workwear & Jobsite Gear",
        item_type="Workwear",
        keywords=(
            r"\bheated (?:hoodie|jacket|vest|glove)",
            r"\bglove liner",
            r"\bwork glove",
            r"\bhoodie\b",
            r"\bjobsite bottle\b",
            r"\bknee pad",
            r"\bkneeling pad\b",
            r"\btool belt\b",
        ),
        attribute_order=_TOOL_ATTRS,
    ),
    # -- building products -------------------------------------------------
    # Railing sits before decking: a `Trex` railing row hits both, and on a tie
    # the earlier category wins, so the more specific one has to come first.
    Category(
        id="railing",
        dept="Building Materials",
        class_name="Decking",
        fine="Railing",
        classpath="Building Materials>Decking & Railing>Railing",
        item_type="Railing",
        keywords=(
            r"\brail kit\b",
            r"\brailing\b",
            r"\bbaluster",
            r"\bt-rail\b",
            r"\bgate\b",
            r"\bpost sleeve\b",
            r"\bpost cap\b",
            r"\bpost trim\b",
            r"\bblank post\b",
            r"\bsupport post\b",
            r"\bpost skirt\b",
        ),
        attribute_order=_DECKING_ATTRS,
    ),
    Category(
        id="decking",
        dept="Building Materials",
        class_name="Decking",
        fine="Composite Decking",
        classpath="Building Materials>Decking & Railing>Deck Boards",
        item_type="Deck Board",
        keywords=(
            r"\bdecking\b",
            r"deck board",
            r"\bfascia\b",
            r"\briser\b",
            # Brand lines that are decking by definition: `1x8-12' Carmel -
            # Trex Lineage` never says "decking", but that is what it is.
            r"\btrex\b",
            r"\bazek\b",
            r"\btimbertech\b",
        ),
        attribute_order=_DECKING_ATTRS,
    ),
    Category(
        id="siding",
        dept="Building Materials",
        class_name="Siding",
        fine="Siding Panels",
        classpath="Building Materials>Siding>Siding Panels",
        item_type="Siding Panel",
        keywords=(
            r"hardie",
            r"smartside",
            r"\bsiding\b",
            r"\bsoffit\b",
            r"\btrim board\b",
            r"\brainscreen\b",
            r"\bsheathing\b",
            r"\bzip system\b",
        ),
        attribute_order=_DECKING_ATTRS,
    ),
    Category(
        id="drywall",
        dept="Building Materials",
        class_name="Drywall",
        fine="Gypsum Board",
        classpath="Building Materials>Drywall>Gypsum Board",
        item_type="Drywall Panel",
        keywords=(r"\bdrywall\b", r"\bgypsum\b", r"\bsheetrock\b", r"\bcement board\b"),
        attribute_order=_DECKING_ATTRS,
    ),
    Category(
        id="windows_doors",
        dept="Building Materials",
        class_name="Windows and Doors",
        fine="Windows and Doors",
        classpath="Building Materials>Windows & Doors>Windows",
        item_type="Window",
        keywords=(
            r"\bwindow\b",
            r"\bpatio door\b",
            r"\bpatio dr\b",
            r"\bentry door\b",
            r"\bskylight\b",
            r"\bskylt\b",
            r"\bslider\b",
            r"\bhopper\b",
            r"\baccess door\b",
            r"\bthreshold\b",
            r"\bgliding\b",
        ),
        attribute_order=_DECKING_ATTRS,
    ),
    # -- electrical --------------------------------------------------------
    Category(
        id="wire_cable",
        dept="Electrical",
        class_name="Wire and Cable",
        fine="Building Wire",
        classpath="Electrical>Wire & Cable>Building Wire",
        item_type="Wire",
        keywords=(
            r"\bwire\b",
            r"\bcord\b",
            r"\bcable\b",
            r"\bromex\b",
            r"\bthhn\b",
            r"\btriplex\b",
            r"\bso cord\b",
        ),
        attribute_order=_WIRE_ATTRS,
    ),
    Category(
        id="distribution",
        dept="Electrical",
        class_name="Power Distribution",
        fine="Load Centers and Breakers",
        classpath="Electrical>Power Distribution>Load Centers & Breakers",
        item_type="Load Center",
        keywords=(r"load center", r"\bbreaker\b", r"\bpanelboard\b", r"\bdisconnect\b"),
        attribute_order=_WIRE_ATTRS,
    ),
    Category(
        id="wiring_devices",
        dept="Electrical",
        class_name="Wiring Devices",
        fine="Wiring Devices",
        classpath="Electrical>Wiring Devices>Switches & Receptacles",
        item_type="Wiring Device",
        keywords=(r"\breceptacle\b", r"\boutlet\b", r"\bwall plate\b", r"\bdimmer\b", r"\bgfci\b"),
        attribute_order=_WIRE_ATTRS,
    ),
    Category(
        id="boxes_covers",
        dept="Electrical",
        class_name="Boxes and Enclosures",
        fine="Boxes and Covers",
        classpath="Electrical>Boxes & Enclosures>Boxes & Covers",
        item_type="Electrical Box",
        keywords=(
            r"\boct box\b",
            r"\bjunction box\b",
            r"\bbox cover\b",
            r"\bhandy box\b",
            r"\bmud ring\b",
            r"\bgfi box\b",
            r"\b\dg cover\b",
            r"\b\dg box\b",
            r"\badjust hanger\b",
            r"\bbox w/(?:bracket|hanger)\b",
        ),
        attribute_order=_WIRE_ATTRS,
    ),
    # -- safety and consumables -------------------------------------------
    Category(
        id="safety_eyewear",
        dept="Safety",
        class_name="Personal Protective Equipment",
        fine="Eye Protection",
        classpath="Safety & Security>Personal Protective Equipment>Eye Protection",
        item_type="Safety Eyewear",
        keywords=(r"\beyewear\b", r"safety glass", r"\bgoggle"),
        attribute_order=_TOOL_ATTRS,
    ),
    Category(
        id="fasteners",
        dept="Hardware",
        class_name="Fasteners",
        fine="Screws and Nails",
        classpath="Hardware>Fasteners>Screws & Nails",
        item_type="Fastener",
        keywords=(r"\bscrew\b", r"\bnail\b", r"\banchor\b", r"\bbolt\b", r"\bfastener\b"),
        attribute_order=_BIT_ATTRS,
    ),
    Category(
        id="tapes_adhesives",
        dept="Building Materials",
        class_name="Adhesives and Sealants",
        fine="Tapes",
        classpath="Building Materials>Adhesives & Sealants>Tapes",
        item_type="Tape",
        keywords=(r"\btape\b", r"\bflashing\b", r"\bsealant\b", r"\bcaulk\b"),
        excludes=(r"tape measure",),
        attribute_order=_DECKING_ATTRS,
    ),
    Category(
        id="mortar",
        dept="Building Materials",
        class_name="Concrete and Masonry",
        fine="Mortar",
        classpath="Building Materials>Concrete & Masonry>Mortar",
        item_type="Mortar",
        keywords=(r"\bmortar\b", r"\bgrout\b", r"\bcast stone\b"),
        attribute_order=_DECKING_ATTRS,
    ),
)


_CATEGORY_BY_ID: dict[str, Category] = {c.id: c for c in CATEGORIES}


def _compiled(patterns: tuple[str, ...]) -> list[re.Pattern[str]]:
    return [re.compile(p, re.I) for p in patterns]


_KEYWORDS: dict[str, list[re.Pattern[str]]] = {
    c.id: _compiled(c.keywords) for c in CATEGORIES
}
_EXCLUDES: dict[str, list[re.Pattern[str]]] = {
    c.id: _compiled(c.excludes) for c in CATEGORIES
}


def get_category(category_id: str) -> Category | None:
    return _CATEGORY_BY_ID.get(category_id)


def classpath_choices() -> list[str]:
    """Every allowed classpath — the candidate list an LLM must choose from."""
    return [c.classpath for c in CATEGORIES]


def category_for_classpath(classpath: str) -> Category | None:
    target = (classpath or "").strip().casefold()
    for category in CATEGORIES:
        if category.classpath.casefold() == target:
            return category
    return None


@dataclass(frozen=True)
class CategoryMatch:
    category: Category
    # How many distinct triggers fired — a weak proxy for confidence.
    hits: int = 1
    matched: tuple[str, ...] = field(default_factory=tuple)


def classify_keywords(text: str) -> CategoryMatch | None:
    """Best keyword match for a part description, or None when nothing fires.

    Scored rather than first-past-the-post: `"49-94-1940 Milw 14\\"x1/8\\"x1\\"
    Masonry Cut Off Disc"` hits both the abrasive and the cut-off category, and
    the one with more evidence should win.
    """
    if not text:
        return None

    best: CategoryMatch | None = None
    for category in CATEGORIES:
        if any(pattern.search(text) for pattern in _EXCLUDES[category.id]):
            continue
        matched = tuple(
            pattern.pattern
            for pattern in _KEYWORDS[category.id]
            if pattern.search(text)
        )
        if not matched:
            continue
        candidate = CategoryMatch(category=category, hits=len(matched), matched=matched)
        if best is None or candidate.hits > best.hits:
            best = candidate
    return best
