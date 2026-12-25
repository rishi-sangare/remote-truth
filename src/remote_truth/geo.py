"""Place-name gazetteer: country names and aliases, US states, Canadian provinces, big tech cities,
regions and time-zone bands. Everything maps to ISO 3166 alpha-2 codes or a small region vocab."""
from __future__ import annotations

import re
from functools import lru_cache

import pycountry

REGIONS = ("EUROPE", "EMEA", "NORTH_AMERICA", "LATAM", "AMERICAS", "APAC", "AFRICA")
TZ_BANDS = ("AMERICAS", "EMEA", "APAC")

# Rough membership, used only to tell when a region is just the parent of countries already listed.
_EUROPE = set("AD AL AT BA BE BG BY CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LI LT LU LV MC MD ME MK MT "
              "NL NO PL PT RO RS SE SI SK SM UA XK".split())
_LATAM = set("AR BO BR CL CO CR CU DO EC GT HN HT JM MX NI PA PE PR PY SV UY VE".split())
_APAC = set("AU BD CN HK ID IN JP KH KR LA LK MM MN MY NP NZ PH PK SG TH TW VN".split())
_AFRICA = set("DZ AO BW CM CI EG ET GH KE MA MU NG RW SN TN TZ UG ZA ZM ZW".split())
_ME = set("AE BH IL JO KW LB OM QA SA TR".split())
REGION_MEMBERS = {
    "EUROPE": _EUROPE, "EMEA": _EUROPE | _AFRICA | _ME, "NORTH_AMERICA": {"US", "CA", "MX"},
    "LATAM": _LATAM, "AMERICAS": _LATAM | {"US", "CA"}, "APAC": _APAC, "AFRICA": _AFRICA,
}

REGION_ALIASES = {
    "EUROPE": ["europe", "european", "eu", "e.u.", "european union", "eea", "european economic area",
               "western europe", "eastern europe", "central europe", "northern europe", "southern europe",
               "nordics", "scandinavia", "dach", "benelux", "baltics", "cee"],
    "EMEA": ["emea"],
    "NORTH_AMERICA": ["north america", "north american", "na"],
    "LATAM": ["latam", "latin america", "south america", "central america", "lat am", "latinoamérica"],
    "AMERICAS": ["americas", "the americas", "amer"],
    "APAC": ["apac", "asia pacific", "asia-pacific", "asia", "anz", "oceania", "southeast asia", "sea region",
             "apj"],
    "AFRICA": ["africa", "sub-saharan africa"],
}

COUNTRY_ALIASES = {
    "US": ["usa", "u.s.", "u.s.a.", "us", "united states", "united states of america", "america", "the us",
           "the states", "us-based", "u.s.-based", "usa-based"],
    "GB": ["uk", "u.k.", "united kingdom", "great britain", "britain", "england", "scotland", "wales",
           "northern ireland", "gb"],
    "KR": ["south korea", "korea"],
    "RU": ["russia"],
    "VN": ["vietnam", "viet nam"],
    "AE": ["uae", "u.a.e.", "united arab emirates", "dubai", "abu dhabi"],
    "CZ": ["czech republic", "czechia"],
    "TR": ["turkey", "türkiye", "turkiye"],
    "NL": ["netherlands", "the netherlands", "holland"],
    "TW": ["taiwan"],
    "IR": ["iran"],
    "BO": ["bolivia"],
    "VE": ["venezuela"],
    "MD": ["moldova"],
    "TZ": ["tanzania"],
    "SY": ["syria"],
    "LA": ["laos"],
    "BN": ["brunei"],
    "CI": ["ivory coast", "côte d'ivoire", "cote d'ivoire"],
    "CD": ["drc", "democratic republic of the congo"],
    "PS": ["palestine"],
    "MK": ["north macedonia", "macedonia"],
    "XK": ["kosovo"],
}

# countries whose short names are common words or names: only match the full name, case-sensitive
AMBIGUOUS_NAMES = {"Jersey", "Georgia", "Chad", "Guinea", "Niger", "Jordan", "Turkey", "Mali", "Oman",
                   "Togo", "Peru", "Cuba", "Iran", "Iraq", "Monaco", "Malta", "Panama", "Israel"}

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "DC": "District of Columbia",
}
CA_PROVINCES = {"ON": "Ontario", "QC": "Quebec", "BC": "British Columbia", "AB": "Alberta",
                "MB": "Manitoba", "SK": "Saskatchewan", "NS": "Nova Scotia", "NB": "New Brunswick",
                "NL": "Newfoundland", "PE": "Prince Edward Island"}

CITIES = {
    "US": ["san francisco", "sf", "bay area", "new york", "nyc", "new york city", "brooklyn", "seattle",
           "austin", "boston", "chicago", "los angeles", "denver", "atlanta", "miami", "palo alto",
           "mountain view", "menlo park", "san jose", "san mateo", "redwood city", "sunnyvale", "oakland",
           "berkeley", "san diego", "portland", "philadelphia", "pittsburgh", "washington, dc",
           "washington dc", "washington d.c.", "dc", "boulder", "salt lake city", "dallas", "houston",
           "nashville", "raleigh", "minneapolis", "detroit", "phoenix", "las vegas", "columbus",
           "cambridge, ma", "somerville", "arlington", "baltimore", "charlotte", "st. louis", "irvine",
           "santa monica", "santa clara", "south san francisco", "jersey city", "hoboken"],
    "CA": ["toronto", "vancouver", "montreal", "montréal", "ottawa", "calgary", "waterloo", "edmonton"],
    "GB": ["london", "manchester", "edinburgh", "cambridge, uk", "oxford", "bristol", "glasgow", "leeds",
           "belfast"],
    "IE": ["dublin", "cork"],
    "DE": ["berlin", "munich", "münchen", "hamburg", "frankfurt", "cologne", "köln", "stuttgart"],
    "FR": ["paris", "lyon"],
    "NL": ["amsterdam", "rotterdam", "utrecht", "the hague", "eindhoven"],
    "ES": ["madrid", "barcelona", "valencia"],
    "PT": ["lisbon", "porto"],
    "IT": ["milan", "rome"],
    "CH": ["zurich", "zürich", "geneva", "lausanne"],
    "AT": ["vienna"],
    "SE": ["stockholm", "gothenburg"],
    "DK": ["copenhagen"],
    "NO": ["oslo"],
    "FI": ["helsinki"],
    "PL": ["warsaw", "krakow", "kraków", "wroclaw", "wrocław"],
    "CZ": ["prague"],
    "RO": ["bucharest", "cluj"],
    "GR": ["athens"],
    "EE": ["tallinn"],
    "LT": ["vilnius"],
    "BE": ["brussels"],
    "IL": ["tel aviv", "tel-aviv", "jerusalem", "herzliya", "haifa"],
    "IN": ["bangalore", "bengaluru", "mumbai", "pune", "hyderabad", "delhi", "new delhi", "gurgaon",
           "gurugram", "noida", "chennai"],
    "SG": ["singapore"],
    "JP": ["tokyo", "osaka"],
    "KR": ["seoul"],
    "AU": ["sydney", "melbourne", "brisbane", "perth"],
    "NZ": ["auckland", "wellington"],
    "BR": ["são paulo", "sao paulo", "rio de janeiro"],
    "AR": ["buenos aires"],
    "MX": ["mexico city", "guadalajara"],
    "CO": ["bogotá", "bogota", "medellín", "medellin"],
    "CN": ["beijing", "shanghai", "shenzhen"],
    "HK": ["hong kong"],
    "TW": ["taipei"],
    "PH": ["manila"],
    "ID": ["jakarta"],
    "AE": ["dubai"],
    "ZA": ["cape town", "johannesburg"],
    "NG": ["lagos"],
    "KE": ["nairobi"],
}

TZ_ABBREV = {  # matched case-sensitive, so "et" in prose or "PT" in "part-time" text stays out
    "AMERICAS": r"\b(?:E[SD]T|C[SD]T|M[SD]T|P[SD]T|ET|PT|CT|MT|BRT|ART|HST|AKST)\b",
    "EMEA": r"\b(?:CET|CEST|GMT|BST|WET|EET|EEST|WAT|EAT|SAST)\b",
    "APAC": r"\b(?:IST|AEST|AEDT|SGT|JST|KST|HKT|NZST|NZDT|AWST|PHT|WIB)\b",
}
TZ_WORDS = {
    "AMERICAS": r"\b(?:eastern|pacific|central|mountain)(?: standard| daylight)? time|\bus(?:-based)? (?:time ?zones?|hours|business hours)|"
                r"north american? (?:time ?zones?|hours)|americas? time ?zones?|us/canada time ?zones?",
    "EMEA": r"\beuropean? (?:time ?zones?|hours|business hours)|\buk (?:time|hours)|emea time ?zones?|"
            r"central european|eastern european|western european|greenwich",
    "APAC": r"\bapac (?:time ?zones?|hours)|asian? time ?zones?|australian (?:time ?zones?|hours)|"
            r"indian standard time|india (?:time|hours)",
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower()).strip()


@lru_cache(maxsize=1)
def country_terms() -> list[tuple[re.Pattern, str, bool]]:
    """(pattern, iso2, case_sensitive). Longest names first so "South Africa" beats "Africa"."""
    terms: dict[str, str] = {}
    for c in pycountry.countries:
        for name in {c.name, getattr(c, "common_name", None)}:
            if name and len(name) > 3:
                terms[name] = c.alpha_2
    for iso, names in COUNTRY_ALIASES.items():
        for n in names:
            terms[n] = iso
    out = []
    for name, iso in sorted(terms.items(), key=lambda kv: -len(kv[0])):
        cs = name in AMBIGUOUS_NAMES or name in ("us", "US", "na", "america", "gb")
        if name in ("us", "gb"):
            pat = re.compile(r"(?<![A-Za-z.])" + name.upper() + r"(?![A-Za-z])")
        elif name == "america":
            pat = re.compile(r"(?<!North )(?<!South )(?<!Latin )(?<!Central )\bAmerica\b(?! time)")
        elif cs:
            pat = re.compile(r"\b" + re.escape(name) + r"\b")
        else:
            pat = re.compile(r"(?<![\w.])" + re.escape(name) + r"(?![\w])", re.I)
        out.append((pat, iso, cs))
    return out


@lru_cache(maxsize=1)
def region_terms() -> list[tuple[re.Pattern, str]]:
    out = []
    for reg, names in REGION_ALIASES.items():
        for n in names:
            if n in ("eu", "na", "amer", "eea", "cee", "anz", "apj", "dach"):
                out.append((re.compile(r"(?<![A-Za-z])" + re.escape(n.upper()) + r"(?![A-Za-z])"), reg))
            else:
                out.append((re.compile(r"(?<![\w])" + re.escape(n) + r"(?![\w])", re.I), reg))
    return sorted(out, key=lambda t: -len(t[0].pattern))


def find_countries(text: str, cities: bool = True) -> set[str]:
    found: set[str] = set()
    t = text
    for pat, iso, _ in country_terms():
        if pat.search(t):
            found.add(iso)
            t = pat.sub(" ", t)
    if re.search(r"\b(?:West|East) Coast\b|Pacific Northwest|\bMidwest\b", text, re.I):
        found.add("US")
    # US state codes after a comma ("Austin, TX") and full state names
    for code, name in US_STATES.items():
        if re.search(r",\s*" + code + r"\b", text) or re.search(r"\b" + re.escape(name) + r"\b", text):
            if name == "Georgia" and re.search(r"Tbilisi|country of Georgia", text):
                continue
            if name == "Washington" and not re.search(r"Washington(,|\s+state|\s+D\.?C)", text):
                continue
            found.add("US")
    for code, name in CA_PROVINCES.items():
        if re.search(r",\s*" + code + r"\b", text) or re.search(r"\b" + re.escape(name) + r"\b", text):
            found.add("CA")
    if cities:
        low = _norm(text)
        for iso, names in CITIES.items():
            for n in names:
                if n in ("sf", "dc", "nyc") and re.search(r"(?<![A-Za-z])" + n.upper() + r"(?![A-Za-z])", text):
                    found.add(iso)
                elif len(n) > 3 and re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", low):
                    found.add(iso)
    # "Georgia" alone is the US state far more often than the country in job posts
    if "GE" in found and not re.search(r"Tbilisi|country of Georgia|Georgia \(country\)", text):
        found.discard("GE")
        found.add("US")
    return found


def find_regions(text: str) -> set[str]:
    found = set()
    t = re.sub(r"South Africa", " ", text)
    for pat, reg in region_terms():
        if pat.search(t):
            found.add(reg)
    return found


def find_tz_bands(text: str) -> set[str]:
    found = set()
    low = text.lower()
    for band, pat in TZ_ABBREV.items():
        if re.search(pat, text):
            found.add(band)
    for band, pat in TZ_WORDS.items():
        if re.search(pat, low):
            found.add(band)
    for m in re.finditer(r"\b(?:utc|gmt)\s*([+\-−–])\s*(\d{1,2})", low):
        sign = -1 if m.group(1) in "-−–" else 1
        off = sign * int(m.group(2))
        found.add(offset_band(off))
    return found


def offset_band(off: int) -> str:
    if off <= -3:
        return "AMERICAS"
    if off <= 4:
        return "EMEA"
    return "APAC"


def country_name(iso: str) -> str:
    c = pycountry.countries.get(alpha_2=iso)
    return getattr(c, "common_name", None) or (c.name if c else iso)
