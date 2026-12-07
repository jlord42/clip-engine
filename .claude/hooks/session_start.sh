#!/bin/bash
# SessionStart: tiny orientation (git state + current task). Kept short to save context.
cd "$CLAUDE_PROJECT_DIR" 2>/dev/null || exit 0
echo "git: $(git status -sb 2>/dev/null | head -1) | uncommitted: $(git status --porcelain 2>/dev/null | wc -l)"
echo "Current task: $(sed -n '3p' tasks/CURRENT_TASK.md 2>/dev/null)"
echo "Start with /project-status if you need run health; end with /session-handover."
