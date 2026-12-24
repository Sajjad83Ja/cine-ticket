---
name: api-contract
description: Write and freeze an OpenAPI contract that backend and frontend build against independently.
---

# API contract
- OpenAPI 3.x, only MVP endpoints. Every endpoint: method, path, auth,
  request/response schemas, error shape, status codes.
- Freeze after human approval. Changes require architect + coordinator gate
  and a version note in the contract file.
- Backend implements it; frontend consumes it; QA tests against it.
