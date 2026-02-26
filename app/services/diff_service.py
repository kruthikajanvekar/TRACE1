"""Diff service – compute unified diff and extract added lines."""

import difflib


def compute_diff(old_text: str | None, new_text: str) -> tuple[str, str]:
    """Return (unified_diff, added_snippets).

    * ``unified_diff`` – full unified diff string.
    * ``added_snippets`` – only the lines that were added (prefixed with ``+``).

    If ``old_text`` is None (first check), the entire content is treated as new.
    """
    old_lines = (old_text or "").splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)

    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile="previous",
            tofile="current",
            lineterm="",
        )
    )

    unified = "\n".join(diff_lines)

    # Extract only truly added content lines (skip diff header lines)
    added = []
    for line in diff_lines:
        if line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:].strip())

    added_snippets = "\n".join(added)
    return unified, added_snippets
