# Current task

**Fix BUGS #1: new Twitch clips are never picked up** (module 4, clip detection).

- Objective: hourly runs send Jason's new clips again.
- Where: `top_clips` in clipper.py (`first: 20`); compare `vod_clips` pagination.
- Done when: `python test_clipper.py` passes, a dispatched run logs "Sent N new" with N > 0 (or, if Jason hasn't
  streamed, more than 20 clips listed), and BUGS.md / CHANGELOG.md are updated.

Owner-side (not code): create the 4 accounts, connect them on Whop, set up Buffer, approve the 6 waiting clips.
