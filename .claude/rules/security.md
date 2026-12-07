---
paths:
  - ".github/**"
  - ".env*"
  - ".claude/**"
  - "run.bat"
---
# Security conventions
- Secrets only as GitHub Actions secrets or local `.env` (gitignored). Never write token values into files, logs, commits or chat.
- Third-party actions pinned to full commit SHAs with the version in a comment.
- Workflow permissions stay minimal (`contents: write` only for the state-saving clip job; scout is read-only).
- Only one runner may poll Telegram: never schedule clip.yml on two runners.
- Don't add permissions that bypass Claude Code prompts, destructive hooks, or automatic deployment.
