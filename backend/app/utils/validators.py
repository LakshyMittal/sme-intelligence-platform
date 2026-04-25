"""
Validators — reusable input validation functions.
"""
import re


GSTIN_REGEX = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
)


def validate_gstin(gstin: str) -> bool:
    """Validate Indian GSTIN format (15-character alphanumeric)."""
    if not gstin:
        return False
    return bool(GSTIN_REGEX.match(gstin.upper().strip()))


def validate_email(email: str) -> bool:
    """Basic email format validation."""
    pattern = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
    return bool(pattern.match(email.strip()))


def validate_pan(pan: str) -> bool:
    """Validate Indian PAN format."""
    pattern = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")
    return bool(pattern.match(pan.upper().strip()))


def sanitize_gstin(gstin: str) -> str:
    """Normalize GSTIN to uppercase, stripped."""
    return gstin.upper().strip()
