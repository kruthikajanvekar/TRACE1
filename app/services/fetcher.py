"""Web page fetcher service – async HTTP client with HTML cleaning."""

import logging
import ssl
from urllib.parse import quote

import certifi
import httpx
from bs4 import BeautifulSoup

from app.core.config import get_settings

logger = logging.getLogger(__name__)

REMOVE_TAGS = {"script", "style", "noscript", "svg", "canvas", "iframe"}

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/133.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}

FALLBACK_HEADERS = {
    **BROWSER_HEADERS,
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.0 Safari/605.1.15"
    ),
}

WAYBACK_AVAILABLE_API = "https://archive.org/wayback/available"
WAYBACK_CDX_API = "https://web.archive.org/cdx/search/cdx"
WAYBACK_FETCH_PREFIX = "https://web.archive.org/web"

FALLBACK_TO_WAYBACK_STATUSES = {401, 403, 404, 429, 500, 502, 503, 504}

_ssl_context = ssl.create_default_context(cafile=certifi.where())


async def fetch_page(url: str) -> tuple[int, str]:
    """Fetch a URL and return (status_code, cleaned_text).

    Raises ``httpx.HTTPError`` on network / timeout failures.
    """
    settings = get_settings()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.FETCH_TIMEOUT),
        follow_redirects=True,
        verify=_ssl_context,
    ) as client:
        live_error: Exception | None = None
        try:
            response = await client.get(url, headers=BROWSER_HEADERS)

            # Some sites block one fingerprint but allow another browser signature.
            if response.status_code in {401, 403, 429}:
                logger.warning(
                    "Primary fetch blocked (%s) for %s. Retrying with fallback headers.",
                    response.status_code,
                    url,
                )
                response = await client.get(url, headers=FALLBACK_HEADERS)

            if response.status_code >= 400:
                response.raise_for_status()
            raw_html = response.text
            cleaned = _clean_html(raw_html)
            logger.debug("Fetched live %s – %d chars cleaned text", url, len(cleaned))
            return response.status_code, cleaned
        except httpx.HTTPStatusError as exc:
            live_error = exc
            status = exc.response.status_code if exc.response is not None else None
            if status not in FALLBACK_TO_WAYBACK_STATUSES:
                raise
            logger.warning(
                "Live fetch failed with HTTP %s for %s. Trying Wayback fallback.",
                status,
                url,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            live_error = exc
            logger.warning("Live fetch timeout/network error for %s. Trying Wayback fallback.", url)

        snapshot_url = await _resolve_wayback_snapshot_url(url, client)
        if not snapshot_url:
            if live_error:
                raise live_error
            raise httpx.HTTPError(f"No Wayback snapshot found for {url}")

        wayback_resp = await client.get(snapshot_url, headers=BROWSER_HEADERS)
        wayback_resp.raise_for_status()
        raw_html = wayback_resp.text
        cleaned = _clean_html(raw_html)
        logger.info("Fetched %s via Wayback snapshot %s", url, snapshot_url)
        return wayback_resp.status_code, cleaned


async def fetch_wayback_change_window(
    url: str,
) -> tuple[str, str, str, str] | None:
    """Return (older_text, newer_text, older_ts, newer_ts) from Wayback snapshots.

    This is used to bootstrap a meaningful first-run diff when local history
    does not yet exist.
    """
    settings = get_settings()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.FETCH_TIMEOUT),
        follow_redirects=True,
        verify=_ssl_context,
    ) as client:
        rows = await _cdx_latest_rows(url, client)
        if len(rows) < 2:
            return None

        older_ts, older_original = rows[-2]
        newer_ts, newer_original = rows[-1]

        if older_ts == newer_ts:
            return None

        older_url = _build_wayback_snapshot_url(older_ts, older_original)
        newer_url = _build_wayback_snapshot_url(newer_ts, newer_original)

        older_resp = await client.get(older_url, headers=BROWSER_HEADERS)
        newer_resp = await client.get(newer_url, headers=BROWSER_HEADERS)
        older_resp.raise_for_status()
        newer_resp.raise_for_status()

        older_text = _clean_html(older_resp.text)
        newer_text = _clean_html(newer_resp.text)
        return older_text, newer_text, older_ts, newer_ts


async def list_wayback_snapshots(
    url: str,
    limit: int = 30,
) -> list[tuple[str, str, str]]:
    """Return recent Wayback snapshots as (timestamp, original, snapshot_url)."""
    safe_limit = max(2, min(limit, 100))
    settings = get_settings()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.FETCH_TIMEOUT),
        follow_redirects=True,
        verify=_ssl_context,
    ) as client:
        rows = await _cdx_latest_rows(url, client, limit=safe_limit)
        snapshots: list[tuple[str, str, str]] = []
        for timestamp, original in rows:
            snapshots.append((timestamp, original, _build_wayback_snapshot_url(timestamp, original)))
        return snapshots


async def fetch_wayback_snapshot_text(url: str, timestamp: str) -> str:
    """Fetch and clean one Wayback snapshot by timestamp for a URL."""
    settings = get_settings()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(settings.FETCH_TIMEOUT),
        follow_redirects=True,
        verify=_ssl_context,
    ) as client:
        snapshot_url = _build_wayback_snapshot_url(timestamp, url)
        resp = await client.get(snapshot_url, headers=BROWSER_HEADERS)
        resp.raise_for_status()
        return _clean_html(resp.text)


async def _resolve_wayback_snapshot_url(url: str, client: httpx.AsyncClient) -> str | None:
    """Resolve the best available Wayback snapshot URL for a target URL."""
    from_available = await _snapshot_from_wayback_available(url, client)
    if from_available:
        return from_available
    return await _snapshot_from_wayback_cdx(url, client)


async def _snapshot_from_wayback_available(url: str, client: httpx.AsyncClient) -> str | None:
    """Use Wayback 'available' API to get closest snapshot."""
    resp = await client.get(WAYBACK_AVAILABLE_API, params={"url": url}, headers=BROWSER_HEADERS)
    if resp.status_code >= 400:
        return None

    data = resp.json()
    closest = data.get("archived_snapshots", {}).get("closest", {})
    if closest.get("available") and closest.get("url"):
        return str(closest["url"])
    return None


async def _snapshot_from_wayback_cdx(url: str, client: httpx.AsyncClient) -> str | None:
    """Fallback to CDX API and pick latest HTTP 200 snapshot."""
    rows = await _cdx_latest_rows(url, client)
    if len(rows) < 1:
        return None

    timestamp, original = rows[-1]
    return _build_wayback_snapshot_url(timestamp, original)


async def _cdx_latest_rows(
    url: str,
    client: httpx.AsyncClient,
    limit: int = 2,
) -> list[tuple[str, str]]:
    """Return recent (timestamp, original) rows from CDX.

    Primary query requests latest rows using ``limit=-2``. If unavailable,
    a bounded fallback query is used and the newest rows are selected.
    """
    params_primary = {
        "url": url,
        "output": "json",
        "fl": "timestamp,original,statuscode,mimetype",
        "filter": "statuscode:200",
        "limit": f"-{max(1, limit)}",
        "from": "1996",
        "to": "2999",
    }
    rows = await _fetch_cdx_rows(client, params_primary)
    if len(rows) >= 1:
        return rows

    params_fallback = {
        "url": url,
        "output": "json",
        "fl": "timestamp,original,statuscode,mimetype",
        "filter": "statuscode:200",
        "limit": "50",
        "from": "1996",
        "to": "2999",
    }
    return await _fetch_cdx_rows(client, params_fallback)


async def _fetch_cdx_rows(
    client: httpx.AsyncClient,
    params: dict[str, str],
) -> list[tuple[str, str]]:
    """Fetch and normalise CDX rows as (timestamp, original)."""
    resp = await client.get(WAYBACK_CDX_API, params=params, headers=BROWSER_HEADERS)
    if resp.status_code >= 400:
        return []

    payload = resp.json()
    if not isinstance(payload, list) or len(payload) < 2:
        return []

    result: list[tuple[str, str]] = []
    for row in payload[1:]:
        if not isinstance(row, list) or len(row) < 2:
            continue
        timestamp = str(row[0]).strip()
        original = str(row[1]).strip()
        if timestamp and original:
            result.append((timestamp, original))
    return result


def _build_wayback_snapshot_url(timestamp: str, original: str) -> str:
    """Build canonical Wayback snapshot URL for a timestamp/original pair."""
    return f"{WAYBACK_FETCH_PREFIX}/{quote(timestamp)}id_/{original}"


def _clean_html(html: str) -> str:
    """Remove scripts/styles and extract meaningful text from HTML."""
    soup = BeautifulSoup(html, "html.parser")

    # Remove unwanted tags entirely
    for tag in soup.find_all(REMOVE_TAGS):
        tag.decompose()

    # Extract text, collapse whitespace
    lines = (line.strip() for line in soup.get_text(separator="\n").splitlines())
    text = "\n".join(line for line in lines if line)
    return text
