---
name: review-change
description: Review the current uncommitted or last-commit diff of clip-engine for bugs, regressions, secret leaks and needless code, via the code-reviewer agent. Use before committing non-trivial changes. (The built-in /code-review is for PRs and broader reviews.)
---
1. `git diff --stat` (or `git show --stat HEAD` if nothing is uncommitted) to scope the review.
2. Launch the `code-reviewer` agent once with: the diff range, the module(s) touched, and what the change is meant to do.
3. Fix confirmed findings; re-run `python test_clipper.py`.
4. Report findings and what was fixed in ≤ 10 lines.
