# Security Policy

## Supported Versions

This repository contains a GitHub profile page and its automation scripts. There are no versioned
releases. The `main` branch is the only supported version.

---

## Reporting a Vulnerability

If you discover a security vulnerability in this repository — including issues in
`scripts/update_profile.py`, the GitHub Actions workflows, or the repository configuration —
**please do not open a public GitHub issue.**

### How to Report

Use [GitHub's private vulnerability reporting](https://github.com/AryanXCode646/AryanXCode646/security/advisories/new)
to submit a report directly to the repository maintainer. This keeps the details confidential
until a fix is in place.

If private reporting is not available for this repository, send a brief description to
**rockstary867@gmail.com** with the subject line `[SECURITY] AryanXCode646 profile repo`.

### What to Include

- A clear description of the issue and its potential impact.
- Steps to reproduce the problem.
- Affected files, functions, or workflow steps.
- Any suggested mitigations, if you have them.

### What Not to Include Publicly

- Proof-of-concept exploit code.
- Tokens, credentials, or secrets of any kind.
- Personal data belonging to other users.

---

## Scope

Security issues that are relevant to this repository include:

- **Token or secret exposure** — a token committed to history, printed to logs, or leaked in
  workflow output.
- **Workflow permission escalation** — a workflow that acquires more permissions than necessary
  for its task.
- **Untrusted input injection** — user-controlled data reaching GitHub API calls, shell commands,
  or file writes without proper validation.
- **Action supply-chain issues** — a pinned action SHA that does not correspond to the declared
  upstream repository or version.
- **Markdown/SVG injection** — repository description or username content that could break table
  rendering or SVG structure when inserted without escaping.

---

## Response

The maintainer will acknowledge security reports within a reasonable time and work toward a fix.
Given the small scope of this repository, response time may vary. There is no formal bug-bounty
program.
