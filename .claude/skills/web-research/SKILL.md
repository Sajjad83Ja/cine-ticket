---
name: web-research
description: Bounded browser-first research for a website domain, with cited sources before requirements.
---

# Web research (browser-first, bounded)

- Primary route: Playwright MCP browser tools. Open a search page or a known
  primary source, read the accessibility snapshot, summarize, then move on.
  One page at a time; no parallel browsing.
- Fallback route: WebSearch/WebFetch only if the browser tools are missing.
  Some model routes block or hang on those tools, so never depend on them.
- Hard caps: 3 searches, 6 opened sources, 12 research tool calls total.
  Prefer primary sources: official docs, regulators, and the products
  themselves. Comparable products and standard feature sets are enough for an
  MVP; do not research exhaustively.
- Incremental writing: create research-notes.md before browsing and append
  claim + URL + date immediately after each source. This preserves progress
  if the session is stopped.
- Blocked page, login wall, CAPTCHA, or timeout: record BLOCKED + URL, skip
  it, and continue. Retry a blocked route at most once. Never log in, submit
  forms, download files, or enter personal data during research.
- If all live routes fail, finish from intake + reasoning and label external
  claims UNVERIFIED. A bounded imperfect research note beats a stuck run.
- Stop when new sources stop changing the requirements.
