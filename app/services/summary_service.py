"""Summary service – call Groq LLM to summarise webpage changes."""

import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are a concise change-summarisation assistant. "
    "Given a diff of a webpage's text content, produce a summary of no more than "
    "{max_words} words that highlights the meaningful changes. "
    "Use citation markers like [S1], [S2] that point to snippet IDs provided below. "
    "Only cite snippet IDs that exist in the provided list. "
    "If there is no meaningful change, reply exactly: "
    '"No meaningful change detected."'
)


def _build_snippet_catalog(added_snippets: str, max_items: int = 12) -> str:
    """Return numbered snippet lines used for summary citations."""
    if not added_snippets.strip():
        return ""

    catalog_lines: list[str] = []
    clean_lines = [line.strip() for line in added_snippets.splitlines() if line.strip()]
    for idx, line in enumerate(clean_lines[:max_items], start=1):
        catalog_lines.append(f"S{idx}: {line[:240]}")
    return "\n".join(catalog_lines)


async def generate_summary(
    diff_text: str,
    added_snippets: str,
    url: str,
) -> str:
    """Send the diff to Groq and return a concise summary string."""
    settings = get_settings()

    if not settings.GROQ_API_KEY:
        logger.warning("GROQ_API_KEY not set – skipping summary.")
        return "Summary unavailable (API key not configured)."

    if not diff_text.strip():
        return "No meaningful change detected."

    system_msg = SYSTEM_PROMPT.format(max_words=settings.SUMMARY_MAX_WORDS)
    snippet_catalog = _build_snippet_catalog(added_snippets)
    user_msg = (
        f"URL: {url}\n\n"
        f"## Diff\n```\n{diff_text[:4000]}\n```\n\n"
        f"## Added lines\n```\n{added_snippets[:2000]}\n```\n\n"
        f"## Snippet IDs for citations\n```\n{snippet_catalog}\n```"
    )

    payload = {
        "model": settings.GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
        "max_tokens": settings.GROQ_MAX_TOKENS,
        "temperature": 0.3,
    }

    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(settings.GROQ_TIMEOUT)
        ) as client:
            resp = await client.post(GROQ_API_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()
    except httpx.TimeoutException:
        logger.error("Groq API timeout for %s", url)
        return "Summary unavailable (API timeout)."
    except httpx.HTTPStatusError as exc:
        logger.error("Groq API HTTP error %s: %s", exc.response.status_code, exc)
        return f"Summary unavailable (HTTP {exc.response.status_code})."
    except Exception as exc:
        logger.exception("Groq API unexpected error: %s", exc)
        return "Summary unavailable (unexpected error)."


async def check_llm() -> bool:
    """Return True if the Groq API is reachable with valid credentials."""
    settings = get_settings()
    if not settings.GROQ_API_KEY:
        return False
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10)) as client:
            resp = await client.post(
                GROQ_API_URL,
                json={
                    "model": settings.GROQ_MODEL,
                    "messages": [{"role": "user", "content": "ping"}],
                    "max_tokens": 5,
                },
                headers={
                    "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
            return resp.status_code == 200
    except Exception:
        return False
