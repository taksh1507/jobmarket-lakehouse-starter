"""Currency symbol to ISO 4217 code mapping and normalization."""
import re
from typing import Optional, Tuple

SYMBOL_TO_CURRENCY = {
    "$": "USD",
    "US$": "USD",
    "USD": "USD",
    "€": "EUR",
    "EUR": "EUR",
    "£": "GBP",
    "GBP": "GBP",
    "CAD$": "CAD",
    "C$": "CAD",
    "CAD": "CAD",
    "A$": "AUD",
    "AUD": "AUD",
    "CHF": "CHF",
    "¥": "JPY",
    "JPY": "JPY",
    "₹": "INR",
    "INR": "INR",
    "Rs.": "INR",
    "SGD": "SGD",
    "SEK": "SEK",
    "NOK": "NOK",
    "DKK": "DKK",
}

def parse_currency(text: Optional[str]) -> Optional[str]:
    """Extract standard ISO-4217 currency code from raw string or symbol."""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned in SYMBOL_TO_CURRENCY:
        return SYMBOL_TO_CURRENCY[cleaned]
    # Check if text contains a known 3-letter currency
    for sym, code in SYMBOL_TO_CURRENCY.items():
        if sym in cleaned:
            return code
    cleaned_upper = cleaned.upper()
    if len(cleaned_upper) == 3 and cleaned_upper.isalpha():
        return cleaned_upper
    return None


def parse_salary_range(text: Optional[str]) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    """Parse salary strings like '$120,000 - $160,000 USD' into min, max, currency."""
    if not text:
        return None, None, None
    currency = parse_currency(text)
    # Find all numeric patterns with optional commas or decimals
    # E.g., 120k, 120,000, 150000
    cleaned = text.replace(",", "")
    numbers = []
    for match in re.finditer(r"\b(\d+(?:\.\d+)?)\s*(k|K)?\b", cleaned):
        val = float(match.group(1))
        if match.group(2):
            val *= 1000
        # Ignore suspiciously low numbers (e.g. 40 hours) unless likely hourly
        if val > 100:
            numbers.append(val)

    if not numbers:
        return None, None, currency
    if len(numbers) == 1:
        return numbers[0], numbers[0], currency
    return min(numbers), max(numbers), currency



_AMOUNT = r"(?:\d{1,2}(?:,\d{2})+,\d{3}|\d{1,3}(?:[,.]\d{3})+|\d+(?:[.,]\d+)?)(?:\s?[kK]\b)?"
_SYMBOL = r"(?:Rs\.?|US\$|CA\$|CAD\$|C\$|A\$|S\$|\$|€|£|₹|¥)"
# "$" is also used for pesos and other dollars, so a code after the range wins
_CODE = r"(?:USD|EUR|GBP|CAD|AUD|INR|SGD|CHF|SEK|NOK|DKK|JPY|MXN|BRL|NZD|HKD|PLN|ILS|ZAR|COP|ARS|CLP)"
_RANGE_RE = re.compile(
    rf"(?P<c1>{_SYMBOL}|{_CODE}\s?)\s?(?P<low>{_AMOUNT})"
    rf"(?:\s?{_CODE})?\s*(?:-|–|—|\bto\b|\band\b)\s*"
    rf"(?:{_SYMBOL}|{_CODE}\s?)?\s?(?P<high>{_AMOUNT})"
    rf"(?:\s?(?P<c2>{_CODE})\b)?"
)
_PAY_CUE_RE = re.compile(r"salary|\bpay\b|compensation|\bOTE\b|earnings|\bwage|base range", re.IGNORECASE)
_PERIOD_RE = re.compile(r"per hour|hourly|/\s?h(?:ou)?r\b|per month|monthly|/\s?month|per week|weekly|/\s?week|per day|/\s?day",
                        re.IGNORECASE)
_RUPEE = r"(?:₹|INR|Rs\.?)"
# "12-18 LPA", "₹12 lakh to ₹18 lakh", "1.2 - 1.5 crore"
_LAKH_RE = re.compile(
    rf"(?P<c1>{_RUPEE})?\s?(?P<low>\d+(?:\.\d+)?)\s?(?:L\b|LPA\b|lakhs?|lacs?|crores?|cr\b)?\s*(?:-|–|—|\bto\b)\s*"
    rf"(?:{_RUPEE})?\s?(?P<high>\d+(?:\.\d+)?)\s?(?P<unit>LPA|lakhs?|lacs?|crores?)\b",
    re.IGNORECASE)
_PREFIXED_CODES = {"CA$": "CAD", "CAD$": "CAD", "C$": "CAD", "A$": "AUD", "S$": "SGD", "US$": "USD"}


def _amount(text: str) -> float:
    number = text.strip()
    if number[-1] in "kK":
        return float(number[:-1].strip().replace(",", ".")) * 1000
    if re.fullmatch(r"\d{1,2}(?:,\d{2})+,\d{3}", number):
        return float(number.replace(",", ""))
    if re.fullmatch(r"\d{1,3}(?:[,.]\d{3})+", number):
        return float(re.sub(r"[,.]", "", number))
    return float(number.replace(",", "."))


def extract_pay_range(
    text: Optional[str], require_cue: bool = True
) -> Tuple[Optional[float], Optional[float], Optional[str], Optional[str]]:
    """
    Find a stated pay range as (min, max, currency, period).

    With `require_cue` (job descriptions) the range must follow a word such as
    "salary" or "pay", so revenue or funding figures are not read as wages.
    The period comes only from words next to the range, never the whole posting.
    """
    for match in _LAKH_RE.finditer(text or ""):
        unit = match["unit"].lower()
        # LPA is only ever pay; "lakh" alone also counts users or rupees of revenue
        if (require_cue and unit != "lpa" and not match["c1"]
                and not _PAY_CUE_RE.search(text[max(0, match.start() - 200):match.start()])):
            continue
        scale = 10_000_000 if unit.startswith("cr") else 100_000
        low, high = float(match["low"]) * scale, float(match["high"]) * scale
        if 0 < low <= high:
            return low, high, "INR", "annual"
    for match in _RANGE_RE.finditer(text or ""):
        start, end = match.span()
        if require_cue and not _PAY_CUE_RE.search(text[max(0, start - 200):start]):
            continue
        low, high = _amount(match["low"]), _amount(match["high"])
        # "$120 - 150k" means both ends are thousands
        if match["high"][-1] in "kK" and low < 1000:
            low *= 1000
        if not 0 < low <= high or text[end:end + 12].lstrip().lower().startswith(("million", "billion", "m ", "bn")):
            continue
        symbol = match["c1"].strip()
        currency = match["c2"] or _PREFIXED_CODES.get(symbol) or parse_currency(symbol)
        nearby = _PERIOD_RE.search(text[max(0, start - 40):end + 30])
        word = nearby.group(0).lower() if nearby else ""
        period = next((name for key, name in (("h", "hourly"), ("month", "monthly"), ("week", "weekly"), ("day", "daily"))
                       if (key in word if key != "h" else ("hour" in word or "hr" in word))), None)
        return low, high, currency, period
    return None, None, None, None
