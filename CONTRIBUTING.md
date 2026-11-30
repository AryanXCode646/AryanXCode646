# Contributing

Thank you for your interest in this repository. It hosts Aryan Saxena's GitHub profile and the
automation that keeps it up to date.

---

## Repository Purpose

This repository serves two functions:

1. **GitHub profile page** — `README.md` is displayed on the GitHub profile landing page.
2. **Profile automation** — `scripts/update_profile.py` fetches live metrics from the GitHub API
   and updates the generated sections inside `README.md` and `assets/profile-metrics.svg` on a
   scheduled workflow.

---

## Python Environment Setup

Python 3.11 or later is required. No third-party runtime dependencies are needed; the updater
uses only the Python standard library. Test dependencies are also from the standard library
(`unittest`, `unittest.mock`).

```bash
# Clone the repository
git clone https://github.com/AryanXCode646/AryanXCode646.git
cd AryanXCode646

# (Optional) create a virtual environment
python3 -m venv .venv
source .venv/bin/activate
```

---

## Installing Test Dependencies

The test suite uses only the Python standard library. No `pip install` step is required for
tests. If you want to run pytest (used in CI):

```bash
pip install pytest
```

---

## Running the Updater Locally

The updater reads `GITHUB_TOKEN` from the environment for authenticated API requests (higher rate
limits). Without a token, public data is fetched unauthenticated (60 requests/hour).

```bash
# Without authentication (read-only public data, low rate limit)
python3 scripts/update_profile.py

# With a personal access token (read:user, public_repo scopes)
GITHUB_TOKEN=ghp_xxxxxxxxxxxx python3 scripts/update_profile.py
```

The script will:
1. Fetch profile data and all public repositories for `AryanXCode646`.
2. Update the `<!-- PROFILE:START --> / <!-- PROFILE:END -->` section in `README.md`.
3. Update the `<!-- ACTIVITY:START --> / <!-- ACTIVITY:END -->` section in `README.md`.
4. Regenerate `assets/profile-metrics.svg` atomically.

**Do not run the updater if network access is unavailable.** It will raise a `RuntimeError`
rather than silently write empty or fabricated data.

---

## Running Tests

```bash
# Using pytest (recommended)
python3 -m pytest -v

# Using unittest directly
python3 -m unittest discover -s tests -v
```

The test suite includes:

- Unit tests for all updater functions (mocked API responses).
- Regression tests that validate the **checked-in** `assets/profile-metrics.svg` and
  `README.md` marker integrity. These catch malformed committed assets independently of whether
  the unit-level generation tests pass.

---

## Code Quality Expectations

- All new code must pass `python3 -m compileall -q scripts tests`.
- Functions must have docstrings.
- Use only the Python standard library for the updater and tests.
- Markdown escaping and XML/HTML escaping must be applied in the correct context — they are not
  interchangeable.
- Atomic writes (`atomic_write_text`) must be used for all file output.
- Tests must mock network calls; no live API requests in the test suite.

---

## Pull Request Procedure

1. Fork the repository and create a feature branch from `main`.
2. Run the full test suite locally and ensure all tests pass.
3. Validate the SVG manually if you modified `build_svg()`:
   ```bash
   python3 -c "import xml.etree.ElementTree as ET; ET.parse('assets/profile-metrics.svg')"
   ```
4. Keep commits focused; write clear commit messages (`fix:`, `feat:`, `test:`, `docs:`, `ci:`).
5. Open a pull request against `main`. CI must pass before merge.
6. Do not commit directly to `main`.

---

## What Not to Do

- Do not add runtime dependencies without a compelling reason.
- Do not fabricate metric values in committed assets.
- Do not run `git reset --hard`, `git clean`, or `git checkout -- .` on working-tree changes
  that have not been reviewed.
- Do not expose tokens in logs, comments, or committed files.
