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
