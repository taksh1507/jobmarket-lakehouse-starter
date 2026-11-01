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

