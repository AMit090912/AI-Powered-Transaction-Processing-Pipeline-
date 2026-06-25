"""Business constants for classification and anomaly detection."""

# The eight categories the LLM is allowed to assign (assignment §5c).
VALID_CATEGORIES = [
    "Food",
    "Shopping",
    "Travel",
    "Transport",
    "Utilities",
    "Cash Withdrawal",
    "Entertainment",
    "Other",
]

# Placeholder written into `category` when the source row had a blank category
# (assignment §5a). These rows are the ones sent to the LLM for classification.
UNCATEGORISED = "Uncategorised"

# Default domestic-only merchants for the USD-anomaly rule (assignment §5b).
# Lower-cased for case-insensitive matching. Overridable via DOMESTIC_MERCHANTS env.
DEFAULT_DOMESTIC_MERCHANTS = {
    "swiggy",
    "ola",
    "irctc",
    "zomato",
    "jio recharge",
    "bookmyshow",
    "hdfc atm",
}

# Deterministic merchant -> category mapping used by the fallback LLM client.
# Keys are matched as case-insensitive substrings of the merchant name; order
# matters only when keys overlap (none currently do).
MERCHANT_CATEGORY_MAP = {
    "swiggy": "Food",
    "zomato": "Food",
    "amazon": "Shopping",
    "flipkart": "Shopping",
    "makemytrip": "Travel",
    "irctc": "Travel",
    "ola": "Transport",
    "uber": "Transport",
    "jio": "Utilities",
    "recharge": "Utilities",
    "hdfc atm": "Cash Withdrawal",
    "atm": "Cash Withdrawal",
    "bookmyshow": "Entertainment",
}
