# Next Week in L&D | Direct Jarvis handoff

Use this prompt in the existing Wednesday 08:00 America/Chicago task only after owner-approved cutover. Keep its current Cloud Environment verification guard, required configuration ID, expected mount and repository origin. Stop if verification is unavailable. Fetch main into a clean checkout and use the actual Chicago date.

Run `python scripts/direct_editorial.py retrieve`. If the command returns an incomplete or failed status, report the specific reason and intake issues. If a package is missing, stale or invalid, report the exact blocker. Never substitute an older draft. For a ready package, present both captions, the roundup period, event count, package ID, author, generation time, warnings and the immutable GitHub link at `/blob/<handoff_commit>/editorial-handoff.json`. Eddie reviews and publishes manually at the intended 09:00 time. Do not rewrite, research, regenerate, dispatch GitHub editorial Actions or publish.
