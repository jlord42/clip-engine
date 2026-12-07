# Backlog

Ordered by the 2026-12-07 output investigation (tasks/SESSION_HANDOVER.md has the numbers).

1. **Clip quality fixes** (video processing): BUGS #3 whisper crash fallback, #10 loudness normalisation, #2 webcam
   card overshoot. Verify with a `clip_ids` preview of the pending clips.
2. **Better post captions** (captions): BUGS #9: replace stream-style titles with the transcript's opening line. No LLM.
3. **More qualifying clips** (sources): needs owner decisions -
   a) Just Chatting clips with the `full` template (45 popular clips were skipped for being Just Chatting vs 35 sent);
   b) join a second campaign (Tom Segura / Jo Koy: footage via files after joining);
   c) only with evidence: `min_views` 100 → 50 adds ~37 clips/week, unproven quality.
4. **Scout fit filter** (discovery): drop non-English, repost-only and app-advert campaigns.
5. **Performance tracking** (analytics): owner logs post links + views; needed before any earnings estimate.
6. **Auto-posting via Postiz** (publishing): only when earnings exceed $29/month; owner's OK.
7. **Home PC runner** (orchestration): when the owner has a personal computer; unlocks YouTube.
