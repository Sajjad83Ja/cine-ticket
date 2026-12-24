---
name: security-review
description: Security checklist review for generated websites.
---

# Security review
- Input validation + parameterized queries; authn/authz on every mutation.
- CORS allowlist, security headers, no stack traces to clients, no secrets in repo.
- XSS: escape user content, no unsafe innerHTML with untrusted data.
- Dependencies: audit, pin versions. Rate-limit auth and write endpoints.
- Report findings as defect tasks with severity and owner.
