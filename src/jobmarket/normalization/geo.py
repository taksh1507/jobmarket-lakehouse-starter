"""India detection and summaries, so India openings can be collected and shown first."""
import re
from collections import Counter
from typing import Any, Dict, List, Optional

# pattern -> display name; spelling variants map to one city
_CITIES = {
    r"bengaluru|bangalore": "Bengaluru", r"hyderabad": "Hyderabad", r"pune": "Pune",
    r"mumbai": "Mumbai", r"gurgaon|gurugram": "Gurugram", r"noida": "Noida",
    r"new delhi|delhi": "Delhi", r"chennai": "Chennai", r"kolkata": "Kolkata",
    r"ahmedabad": "Ahmedabad", r"jaipur": "Jaipur", r"kochi|cochin": "Kochi", r"indore": "Indore",
    r"coimbatore": "Coimbatore", r"chandigarh|mohali": "Chandigarh",
}
_CITY_RES = [(re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE), name) for pattern, name in _CITIES.items()]
_INDIA_RE = re.compile(r"\bindia\b", re.IGNORECASE)


def indian_cities(location: Optional[str]) -> List[str]:
    """Indian cities named in a location string."""
    return [name for pattern, name in _CITY_RES if pattern.search(location or "")]


def is_india(location: Optional[str]) -> bool:
    return bool(_INDIA_RE.search(location or "")) or bool(indian_cities(location))


def is_india_job(raw: Dict[str, Any]) -> bool:
    """Whether a provider's raw posting names India, whatever fields it uses."""
    categories = raw.get("categories") or {}
    if str(raw.get("country") or "").upper() == "IN":
        return True
    fields = (raw.get("location"), raw.get("candidate_required_location"), raw.get("locationRestrictions"),
              categories.get("location"), categories.get("allLocations"))
    return any(is_india(str(value)) for value in fields if value)


def india_summary(records: List[Dict[str, Any]], top: int = 8) -> Dict[str, Any]:
    """Counts for India postings: total, share, top cities and top employers."""
    india = [r for r in records if r.get("country") == "IN"]
    cities = Counter(city for r in india for city in indian_cities(r.get("location")))
    companies = Counter(r.get("company_name") for r in india if r.get("company_name"))
    return {
        "postings": len(india),
        "share_pct": round(100 * len(india) / len(records), 1) if records else None,
        "cities": [{"name": name, "count": count} for name, count in cities.most_common(top)],
        "companies": [{"name": name, "count": count} for name, count in companies.most_common(top)],
    }


# ISO numeric id (as used by the dashboard map) -> pattern. Unrecognized places are never guessed.
_COUNTRIES = {
    "840": (r"\bUSA?\b|United States|, (?:CA|NY|TX|WA|MA|IL|CO)\b|New York|San Francisco|Seattle", 0),
    "826": (r"\bUK\b|United Kingdom|\bLondon\b", 0),
    "276": (r"Germany|Deutschland|\bBerlin\b|\bMunich\b", 0),
    "250": (r"\bFrance\b|\bParis\b", 0),
    "124": (r"\bCanada\b|\bToronto\b|\bVancouver\b", 0),
    "392": (r"\bJapan\b|\bTokyo\b", 0),
    "528": (r"Netherlands|\bAmsterdam\b", 0),
    "372": (r"\bIreland\b|\bDublin\b", 0),
    "036": (r"\bAustralia\b|\bSydney\b|\bMelbourne\b", 0),
    "076": (r"\bBrazil\b|\bBrasil\b|S[aã]o Paulo", 0),
    "484": (r"\bMexico\b", 0),
    "724": (r"\bSpain\b|\bMadrid\b|\bBarcelona\b", 0),
    "616": (r"\bPoland\b|\bWarsaw\b", 0),
}
_COUNTRY_RES = [(code, re.compile(pattern, flags)) for code, (pattern, flags) in _COUNTRIES.items()]
# Words that may surround a city without naming another place
_CITY_QUALIFIERS = re.compile(
    r"\b(?:india|ind|in|karnataka|telangana|maharashtra|haryana|uttar pradesh|tamil nadu|west bengal|"
    r"gujarat|rajasthan|kerala)\b|[\s,()/-]+", re.IGNORECASE)


def place_label(location: str) -> str:
    """One name for the spellings of a single Indian city, e.g. 'Bangalore, IND'."""
    for pattern, name in _CITY_RES:
        rest = pattern.sub("", location)
        if rest != location and not _CITY_QUALIFIERS.sub("", rest):
            return f"{name}, India"
    return location


def country_counts(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Postings per country across all records; one naming several counts in each."""
    counts: Counter = Counter()
    for record in records:
        location = record.get("location") or ""
        found = {code for code, pattern in _COUNTRY_RES if pattern.search(location)}
        if record.get("country") == "IN" or is_india(location):
            found.add("356")
        counts.update(found)
    return [{"id": code, "count": count} for code, count in counts.most_common()]
