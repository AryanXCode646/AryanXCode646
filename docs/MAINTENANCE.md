# Maintenance Guide

This document describes how the profile automation works, how to operate it, and how to
troubleshoot common failures. All descriptions reflect the actual implementation in
`scripts/update_profile.py` and the three workflows in `.github/workflows/`.

---

## How Metrics Are Retrieved

The updater (`scripts/update_profile.py`) uses the **GitHub REST API v3** via Python's standard
`urllib.request`. No third-party HTTP libraries are used.

### API calls made

| Endpoint | Purpose |
| :--- | :--- |
| `GET /users/{username}` | Profile data: `public_repos`, `followers`, `following` |
| `GET /users/{username}/repos?type=owner&sort=pushed&direction=desc&per_page=100` | First page of owned repositories |
| Subsequent pages via `Link` header | Remaining pages when more than 100 repos exist |

### Authentication

If `GITHUB_TOKEN` is present in the environment, an `Authorization: Bearer <token>` header is
sent. Without a token, requests are unauthenticated (60 requests/hour rate limit). The workflow
supplies `secrets.GITHUB_TOKEN` automatically.

### Rate-limit handling

`get_json_with_headers()` checks the `X-RateLimit-Remaining` header on HTTP 403/429 responses
and raises `RuntimeError` with the reset timestamp when the limit is exhausted. It does not retry
automatically.

### Pagination

`fetch_all_repos()` follows `Link: <url>; rel="next"` headers until no next page is found,
accumulating all owned repositories regardless of count.

---

## How Featured Projects Are Updated

The featured projects section in `README.md` is **manually authored**. It is not managed by the
updater. To update a project description or add a new one, edit the relevant section of
`README.md` directly (outside the marker pairs).

Verify repository URLs against the actual GitHub repository list before publishing.

---

## README Marker Behavior

The updater replaces content inside two marker pairs:

```
<!-- PROFILE:START --> ... <!-- PROFILE:END -->
<!-- ACTIVITY:START --> ... <!-- ACTIVITY:END -->
```

**Rules enforced at runtime:**

- Each marker must appear exactly once.
- The end marker must follow the start marker.
- If a marker is missing, duplicated, or misordered, the updater raises `RuntimeError` and
  writes nothing.

**What the updater does NOT touch:**

Everything outside the two marker pairs is left exactly as written. The updater uses atomic file
replacement (`os.replace`) so a partial write can never corrupt the README.

---

## How SVG Generation Works

`build_svg(profile, repos, now)` generates a self-contained SVG card in memory using Python's
`html.escape()` for all embedded values. The card contains four metric tiles:

| Tile | Source |
| :--- | :--- |
| PUBLIC REPOS | `profile["public_repos"]` |
| OWNED STARS | Sum of `stargazers_count` across non-fork, non-archived repos |
| FOLLOWERS | `profile["followers"]` |
| FOLLOWING | `profile["following"]` |

The SVG is validated by `xml.etree.ElementTree.fromstring()` inside the test suite
(`TestCheckedInAssets.test_checked_in_svg_is_valid_xml`) and by an inline CI validation step.
Only then is it written to `assets/profile-metrics.svg` atomically.

---

## How to Run Profile Updates

### Locally (unauthenticated — public data only)

```bash
cd /path/to/AryanXCode646
python3 scripts/update_profile.py
```

### Locally (authenticated — higher rate limits)

```bash
GITHUB_TOKEN=ghp_xxxxxxxxxxxx python3 scripts/update_profile.py
```

### Trigger the workflow manually

1. Go to **Actions → Profile Telemetry** in the GitHub repository.
2. Click **Run workflow**.
3. The workflow will update profile data and push changes to `main` if anything changed.

---

## How to Inspect Failed GitHub Actions

1. Open **Actions** in the repository.
2. Click the failed workflow run.
3. Expand the failed step to read the full log output.
4. Common failure indicators:
   - `RuntimeError: GitHub API rate limit exceeded` — wait for the reset time shown.
   - `RuntimeError: GitHub API request failed … HTTP Error 401` — the token is missing or expired.
   - `xml.etree.ElementTree.ParseError` — the committed SVG is malformed; regenerate it locally.
   - `RuntimeError: Missing marker block` — a marker was accidentally deleted from `README.md`.

---

## How to Troubleshoot API Rate Limits

The unauthenticated rate limit is **60 requests per hour per IP**. The authenticated limit is
**5,000 requests per hour**. The profile update requires at most a few requests.

To check the current rate-limit status:

```bash
curl -s https://api.github.com/rate_limit | python3 -m json.tool
```

If the workflow fails with a rate-limit error:

- Confirm that `secrets.GITHUB_TOKEN` is configured in the repository settings.
- Check whether another workflow or tool is consuming the API budget.
- Wait until the `X-RateLimit-Reset` timestamp (Unix epoch) passes.

---

## How Contribution Snake Publishing Works

The snake workflow (`.github/workflows/snake.yml`) runs
[Platane/snk](https://github.com/Platane/snk) pinned to a full commit SHA:

```
Platane/snk@d8f6715049803e982ee5ff501b6b9b7d5deeb09b # v3
```

It generates three files in the `dist/` working directory:

| File | Description |
| :--- | :--- |
| `dist/github-snake.svg` | Light-mode contribution snake |
| `dist/github-snake-dark.svg` | Dark-mode contribution snake |
| `dist/ocean.gif` | Animated ocean variant |

[crazy-max/ghaction-github-pages](https://github.com/crazy-max/ghaction-github-pages) then pushes
the `dist/` directory to the `output` branch.

The README references those files at:

```
https://raw.githubusercontent.com/AryanXCode646/AryanXCode646/output/github-snake.svg
https://raw.githubusercontent.com/AryanXCode646/AryanXCode646/output/github-snake-dark.svg
```

If the snake image does not render on the profile, check that:

1. The `output` branch exists in the remote repository.
2. At least one workflow run of `Generate Snake Contribution Grid` has succeeded.
3. The raw GitHub URL paths above match what was actually published.

To trigger snake regeneration manually: **Actions → Generate Snake Contribution Grid → Run workflow**.

---

## Action SHA Provenance

The three workflows pin actions to full 40-character commit SHAs:

| Action | Pinned SHA | Declared version |
| :--- | :--- | :--- |
| `actions/checkout` | `11d5960a326750d5838078e36cf38b85af677262` | v4 |
| `actions/setup-python` | `a26af69be951a213d495a4c3e4e4022e16d87065` | v5 |
| `Platane/snk` | `d8f6715049803e982ee5ff501b6b9b7d5deeb09b` | v3 |
| `crazy-max/ghaction-github-pages` | `c0d7ff0487ee0415efb7f32dab10ea880330b1dd` | v3.1.0 |

> **Note:** SHA pins establish syntax validity, not provenance. These SHAs were not independently
> verified against the upstream repositories in this environment (network-verified SHA checks were
> not completed). Dependabot is configured to send weekly pull requests when new action versions
> are released; review those PRs before merging.

---

## Remaining Limitations

- The updater does not retry on transient network errors. A temporary failure causes the
  workflow step to fail without a fallback.
- Language statistics count repositories, not lines of code. The numbers reflect repository
  counts, not actual code volume.
- The profile does not reflect private repository activity.
- The `output` branch hosting the snake SVGs cannot be verified from this environment without
  network access to the raw GitHub CDN.
