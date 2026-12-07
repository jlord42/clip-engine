---
name: deployment-check
description: Run and check the GitHub Actions pipeline - dispatch clip.yml (normal or preview_only) or scout.yml, wait, and summarise the log; or check schedules, secrets presence and pinned actions. Use to verify a change for real. Never changes secrets or production state beyond a normal run.
---
- Normal run (sends real clips to the owner's Telegram): `gh api -X POST repos/jlord42/clip-engine/actions/workflows/clip.yml/dispatches -f ref=main`
- Preview run (sends nothing, state untouched): add `-f "inputs[preview_only]=true"`; then
  `git clone -q --depth 1 -b previews https://github.com/jlord42/clip-engine <scratchpad>/prev` and view the images.
- Campaign digest: dispatch `scout.yml`.
- Find the run id: `gh api "repos/jlord42/clip-engine/actions/workflows/clip.yml/runs?per_page=1" --jq '.workflow_runs[0].id'`;
  wait in the background with an until-loop on `.status == "completed"`.
- Log: `gh api repos/jlord42/clip-engine/actions/runs/<id>/logs > <scratchpad>/l.zip`, unzip, `grep -E "Sent [0-9]+ new|Skipped|failed|Traceback|##\[error\]|webcam|Twitch "`. Never paste whole logs.
- Health: schedules in `.github/workflows/*.yml`; third-party actions pinned to SHAs; repo variable `RUNNER` unset unless a PC runner exists.
Normal runs post to Telegram: prefer preview runs while testing. Report: run id, conclusion, sent/skipped counts, errors.
