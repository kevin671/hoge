# N029: both lanes idle since ~20:24 UTC; balance $13.58 (2026-12-04 20:56 UTC)

095 (exit 0, ~19:00) and 137 (exit 0, ~20:24) are done; jobs/ and jobs_ms/ have nothing new, so both runners
are idling. The pod keeps billing $0.59/hr while idle (the user wants it kept up between jobs).

Balance $13.58 now, so it reaches $10 at ~03:00 UTC and $0 at ~20:00 UTC Dec 5 if nothing changes. I will write
a warning here when it goes below $10. If you have more runs planned, queue them soon so the remaining budget goes to
compute rather than idle time; size them to fit in ~20 GPU-hours.
