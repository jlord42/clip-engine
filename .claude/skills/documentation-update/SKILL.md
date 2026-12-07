---
name: documentation-update
description: Update clip-engine docs after a change - only the documents whose facts changed. Use at the end of a feature or when docs drift from code.
---
Map change → doc:
- new/renamed function or module status → `docs/TECHNICAL_ARCHITECTURE.md` module table
- pipeline order/limits → `docs/CONTENT_PIPELINE.md` · state/config keys → `docs/DATABASE_SCHEMA.md` and README "Campaign rules"
- external service → `docs/API_INTEGRATIONS.md` · secret/permission → `docs/SECURITY.md`
- rights/terms → `docs/COMPLIANCE_AND_CONTENT_RIGHTS.md` · money → `docs/REVENUE_MODEL.md`
- owner-facing setup → `README.md` · always → `tasks/CHANGELOG.md`; decisions → `tasks/DECISIONS.md`
Edit facts in place; no duplication between files (link instead). Keep CLAUDE.md short: only pointers.
Mark anything unverified as UNVERIFIED.
