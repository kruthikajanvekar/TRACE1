"""Validation utilities."""

from urllib.parse import urlparse


def validate_url(url: str) -> str:
    """Validate and normalise a URL.

    Raises ValueError if the URL is invalid.
    """
    url = url.strip()
    if not url:
        raise ValueError("URL must not be empty.")

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError(
            f"Invalid URL scheme '{parsed.scheme}'. Only http and https are allowed."
        )

    if not parsed.netloc:
        raise ValueError("URL must include a valid domain.")

    # Reconstruct to normalise
    return parsed.geturl()
