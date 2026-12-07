---
name: project-status
description: Concise project health report - last runs, clips sent, approvals waiting, open bugs, current task. Cheap; use at the start of a session or when the owner asks "how is it going".
---
Run, without reading files whole:
- `gh api "repos/jlord42/clip-engine/actions/runs?per_page=6" --jq '.workflow_runs[] | "\(.name) \(.conclusion) \(.created_at)"'`
- Latest clip run's sent count: download its log zip into the scratchpad and `grep -ohE "Sent [0-9]+ new|Twitch [^:]+: [0-9]+ clips[^,]*" | sort -u`.
- `git pull -q --rebase && python -c "import json;s=json.load(open('state.json'));print(len(s['pending']),'pending',sum(d.get('status')=='approved' for d in s['done'].values()),'approved',len(s.get('links',[])),'links queued')"`
- First lines of `tasks/CURRENT_TASK.md`; count of `tasks/BUGS.md` items.
Output at most 12 lines: runs ✅/❌, clips sent in last 6 runs, pending/approved, campaigns live, top bug, current task,
then the owner's next steps as plain bullets with links.
