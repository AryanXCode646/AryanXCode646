"""GitHub profile telemetry updater – cleaned implementation.

All functionality uses only the Python standard library and adheres to strict
validation of README markers, atomic file writes, and robust GitHub API handling.
"""

from __future__ import annotations

import html
import json
import os
import re
import tempfile
from datetime import UTC, datetime, timezone
from pathlib import Path
from typing import Any, List, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# ---------------------------------------------------------------------------
# Configuration constants
# ---------------------------------------------------------------------------
DEFAULT_USERNAME = "AryanXCode646"
DEFAULT_TIMEOUT = 30  # seconds
MAX_DESCRIPTION_LEN = 82
ACTIVITY_LIMIT = 6
API = "https://api.github.com"  # alias used by tests

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"  # exposed for tests
SVG = ROOT / "assets" / "profile-metrics.svg"  # exposed for tests

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
_NEXT_LINK_RE = re.compile(r"<([^>]+)>;\s*rel=\"next\"")


def resolve_username() -> str:
    """Resolve the GitHub username with environment‑variable precedence.

    1. PROFILE_USERNAME
    2. GITHUB_REPOSITORY_OWNER
    3. DEFAULT_USERNAME
    """
    for var in ("PROFILE_USERNAME", "GITHUB_REPOSITORY_OWNER"):
        val = os.getenv(var, "").strip()
        if val:
            return val
    return DEFAULT_USERNAME


def _build_headers() -> dict[str, str]:
    """Construct request headers for the GitHub API.

    Uses the resolved username for the User‑Agent header. If a GITHUB_TOKEN is
    present, adds an Authorization header.
    """
    username = resolve_username()
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{username}-profile-telemetry",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def get_json_with_headers(path_or_url: str, *, timeout: int = DEFAULT_TIMEOUT) -> Tuple[Any, dict[str, str]]:
    """Fetch JSON from the GitHub REST API together with response headers.
    """
    url = path_or_url if path_or_url.startswith("https://") else f"{API}{path_or_url}"
    request = Request(url, headers=_build_headers())
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read()
            headers = {k.lower(): v for k, v in response.headers.items()} if response.headers else {}
            data = json.loads(raw.decode("utf-8"))
            return data, headers
    except HTTPError as exc:
        remaining = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
        reset = exc.headers.get("X-RateLimit-Reset") if exc.headers else None
        if exc.code in (403, 429) and remaining == "0":
            raise RuntimeError(
                f"GitHub API rate limit exceeded for {path_or_url} (reset={reset}): {exc}"
            ) from exc
        raise RuntimeError(f"GitHub API request failed for {path_or_url}: {exc}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"GitHub API network error for {path_or_url}: {exc}") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"GitHub API returned invalid JSON for {path_or_url}: {exc}") from exc


def get_json(path_or_url: str, *, timeout: int = DEFAULT_TIMEOUT) -> Any:
    """Convenience wrapper returning only the parsed JSON payload.
    """
    data, _ = get_json_with_headers(path_or_url, timeout=timeout)
    return data


def fetch_all_repos(username: str, *, timeout: int = DEFAULT_TIMEOUT) -> List[dict[str, Any]]:
    """Retrieve *all* public repositories owned by ``username``.

    Handles pagination via the ``Link`` response header.
    """
    repos: List[dict[str, Any]] = []
    next_url: str | None = f"/users/{username}/repos?type=owner&sort=pushed&direction=desc&per_page=100"
    while next_url:
        page_data, headers = get_json_with_headers(next_url, timeout=timeout)
        if not isinstance(page_data, list):
            raise TypeError(
                f"Expected list of repositories from GitHub API, got {type(page_data).__name__}"
            )
        repos.extend(page_data)
        link_header = headers.get("link", "")
        match = _NEXT_LINK_RE.search(link_header)
        next_url = match.group(1) if match else None
    return repos


def filter_active_owned_repos(repos: List[dict[str, Any]]) -> List[dict[str, Any]]:
    """Return non‑fork, non‑archived repositories sorted by most recent push.
    """
    active = [r for r in repos if not r.get("fork", False) and not r.get("archived", False)]
    return sorted(active, key=lambda r: r.get("pushed_at", ""), reverse=True)


def date_only(value: str | None) -> str:
    """Convert an ISO‑8601 timestamp to ``YYYY‑MM‑DD`` or return an em dash.
    """
    if not value:
        return "—"
    iso = value.replace("Z", "+00:00")
    return datetime.fromisoformat(iso).strftime("%Y-%m-%d")


def escape_markdown_table_cell(text: str) -> str:
    """Sanitise arbitrary text for safe rendering inside a Markdown table cell.
    """
    normalized = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    escaped = html.escape(normalized, quote=True)
    return escaped.replace("|", "\\|")


def update_marker(text: str, start: str, end: str, content: str) -> str:
    """Replace the block between ``start`` and ``end`` markers with *content*.

    Raises ``RuntimeError`` for missing, duplicate, or mis‑ordered markers.
    """
    start_cnt = text.count(start)
    end_cnt = text.count(end)
    if start_cnt == 0 or end_cnt == 0:
        raise RuntimeError(f"Missing marker block: {start} / {end}")
    if start_cnt > 1 or end_cnt > 1:
        raise RuntimeError("Duplicate marker block detected")
    start_idx = text.index(start) + len(start)
    end_idx = text.index(end)
    if end_idx < start_idx:
        raise RuntimeError("Malformed marker order: end appears before start")
    before = text[:start_idx]
    after = text[end_idx:]
    new_block = f"\n{content}\n"
    return f"{before}{new_block}{after}"


def build_profile(profile: dict[str, Any], repos: List[dict[str, Any]], now: str) -> str:
    """Generate the Markdown telemetry table.
    """
    owned = filter_active_owned_repos(repos)
    stars = sum(int(r.get("stargazers_count", 0)) for r in owned)
    # Language aggregation
    lang_counts: dict[str, int] = {}
    for r in owned:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    top_langs = sorted(lang_counts.items(), key=lambda i: (-i[1], i[0]))[:5]
    lang_text = " · ".join(f"`{name}` ({count})" for name, count in top_langs) or "—"
    latest = owned[0] if owned else None
    latest_link = (
        f"[`{latest['name']}`]({latest['html_url']})" if latest else "—"
    )
    rows = [
        "| Metric | Current Value |",
        "| :--- | :---: |",
        f"| **Public Repositories** | `{int(profile.get('public_repos') or 0):,}` |",
        f"| **Active Owned Repositories** | `{len(owned):,}` |",
        f"| **Stars (Active Owned, excl. forks)** | `★ {stars:,}` |",
        f"| **Followers** | `{int(profile.get('followers') or 0):,}` |",
        f"| **Following** | `{int(profile.get('following') or 0):,}` |",
        f"| **Latest Active Repository** | {latest_link} |",
        f"| **Top Languages (Active Owned)** | {lang_text} |",
        f"| **Telemetry Updated** | `{now}` |",
    ]
    return "\n".join(rows)


def build_activity(repos: List[dict[str, Any]], now: str) -> str:
    """Generate the recent‑activity Markdown table (max ``ACTIVITY_LIMIT`` entries).
    """
    active = filter_active_owned_repos(repos)[:ACTIVITY_LIMIT]
    header = [
        "| Repository | Description | Language | Stars | Last Pushed |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    if not active:
        return "\n".join(header + ["| — | No active non-fork repositories found. | — | — | — |"])
    rows = []
    for repo in active:
        desc = str(repo.get("description") or "—")
        collapsed = " ".join(desc.replace("\r", " ").replace("\n", " ").split())
        if len(collapsed) > MAX_DESCRIPTION_LEN:
            collapsed = collapsed[: MAX_DESCRIPTION_LEN - 3] + "..."
        name = escape_markdown_table_cell(str(repo.get("name") or "—"))
        url = str(repo.get("html_url") or "#")
        lang = str(repo.get("language") or "—")
        stars = int(repo.get("stargazers_count") or 0)
        pushed = date_only(repo.get("pushed_at"))
        rows.append(
            f"| **[{name}]({url})** | {escape_markdown_table_cell(collapsed)} | `{lang}` | ★ {stars:,} | `{pushed}` |"
        )
    footer = f"> Automatically synchronized from GitHub on `{now}`."
    return "\n".join(header + rows + ["", footer])


def build_svg(profile: dict[str, Any], repos: List[dict[str, Any]], now: str) -> str:
    """Generate an accessible SVG card summarising the profile metrics.
    """
    username = resolve_username()
    owned = filter_active_owned_repos(repos)
    stars = sum(int(r.get("stargazers_count", 0)) for r in owned)
    values = [
        ("PUBLIC REPOS", f"{int(profile.get('public_repos') or 0):,}"),
        ("OWNED STARS", f"★ {stars:,}"),
        ("FOLLOWERS", f"{int(profile.get('followers') or 0):,}"),
        ("FOLLOWING", f"{int(profile.get('following') or 0):,}"),
    ]
    start_x = 14
    card_width = 190
    gap = 12
    parts: List[str] = []
    for idx, (label, value) in enumerate(values):
        x = start_x + idx * (card_width + gap)
        parts.append(
            f"""
  <g transform=\"translate({x},30)\">
    <rect width=\"190\" height=\"104\" rx=\"12\" fill=\"#111827\" stroke=\"#334155\"/>
    <text x=\"18\" y=\"34\" font-family=\"ui-monospace, SFMono-Regular, Menlo, monospace\"
          font-size=\"12\" fill=\"#94a3b8\">{html.escape(label, quote=True)}</text>
    <text x=\"18\" y=\"76\" font-family=\"ui-monospace, SFMono-Regular, Menlo, monospace\"
          font-size=\"26\" font-weight=\"700\" fill=\"#f8fafc\">{html.escape(value, quote=True)}</text>
  </g>
"""
        )
    header = html.escape(f"{username.upper()} / PROFILE TELEMETRY", quote=True)
    footer = html.escape(f"last synchronized: {now} (stars exclude forks and archived repos)", quote=True)
    cards = "\n".join(parts)
    return f"""
<svg xmlns=\"http://www.w3.org/2000/svg\"
  width=\"820\" height=\"190\" viewBox=\"0 0 820 190\" role=\"img\" aria-labelledby=\"telemetry-title telemetry-desc\">
  <title id=\"telemetry-title\">{html.escape(username, quote=True)} GitHub Profile Telemetry</title>
  <desc id=\"telemetry-desc\">Public repositories, active owned stars, followers, and following counts.</desc>
  <rect width=\"100%\" height=\"100%\" rx=\"16\" fill=\"#020617\"/>
  <text x=\"20\" y=\"20\" font-family=\"ui-monospace, SFMono-Regular, Menlo, monospace\"
        font-size=\"11\" fill=\"#64748b\">{header}</text>
{cards}
  <text x=\"20\" y=\"166\" font-family=\"ui-monospace, SFMono-Regular, Menlo, monospace\"
        font-size=\"11\" fill=\"#64748b\">{footer}</text>
</svg>
"""


def atomic_write_text(path: Path, content: str, encoding: str = "utf-8") -> None:
    """Write *content* atomically to *path* using a temporary file in the same directory.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def main() -> None:
    username = resolve_username()
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    profile = get_json(f"/users/{username}")
    repos = fetch_all_repos(username)

    readme_text = README.read_text(encoding="utf-8")
    readme_text = update_marker(
        readme_text,
        "<!-- PROFILE:START -->",
        "<!-- PROFILE:END -->",
        build_profile(profile, repos, now),
    )
    readme_text = update_marker(
        readme_text,
        "<!-- ACTIVITY:START -->",
        "<!-- ACTIVITY:END -->",
        build_activity(repos, now),
    )
    atomic_write_text(README, readme_text)
    atomic_write_text(SVG, build_svg(profile, repos, now))
    print(f"Profile synchronized for {username}: {now}")


if __name__ == "__main__":
    main()
