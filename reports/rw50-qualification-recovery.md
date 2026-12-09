# RW50 qualification recovery benchmark

**Result:** Seven eligible and selected in the live replay, compared with three in the December 2 protected input and four in the later same-day acceptance package. The replay used the same 29 canonical candidates for December 6–12. The original protected input remains at commit `b0f68c9d19c72d1507832bc74b2c9695ed9433ed`. Live source checks ran December 2 at 08:47:48–08:48:02 America/Chicago. [Protected baseline](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/pull/34) · [Same-day package](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/blob/7501e76294bf372048e97d0e56ecfa42936371b7/editorial-handoff.json)

| Metric | Archived December 2 checks, replayed | New live checks |
| --- | ---: | ---: |
| Discovered canonical candidates | 29 | 29 |
| Initially verified | 3 | 7 |
| Needs review | 26 | 22 |
| Newly eligible using stored evidence only | 0 | — |
| Recovered by an additional secondary fetch | 0 | 0 |
| Verified with inaccessible registration and official-page support | 0 | 1 |
| Rejected | 0 | 0 |
| Still unresolved | 26 | 22 |
| Editorially eligible | 3 | 7 |
| Selected | 3 | 7 |

The archived checks had 14 unconfirmed detail results, nine unreachable registration results, and three registration not-found results. They did not preserve the organizer-to-registration links needed to recover a blocked form. The live verification recovered three additional events relative to the four-event same-day package by separating official event facts from registration form parseability. All three passed the first live pass with the new rule. The fourth addition relative to the three-event archive, APPR, had a freshly confirmed same-URL event and registration page and had already appeared in the same-day acceptance package. No live candidate needed and passed an extra secondary fetch in this sample. The bounded multi-page recovery path passed fixtures.

| Addition relative to the archived input | Live evidence | Registration outcome |
| --- | --- | --- |
| Ann Arbor ATD — Human Skills at Work | [Official event page](https://www.a2atd.org/event-6853470) confirmed the identity, organizer, dated start, timezone and virtual format, and linked the original registration path. | HTTP 200, form did not independently establish all facts. |
| Leadership Strategies — Intro to Facilitating Groups | [Official webinar listing](https://www.leadstrat.com/services/facilitation-webinars/) confirmed the facts and linked the event-specific Contrast destination. | HTTP 200, form did not independently establish all facts. |
| Online Learning Consortium — Supporting Accessibility through Copyright and Fair Use | [Official webinar page](https://onlinelearningconsortium.org/webinar/supporting-accessibility-through-copyright-and-fair-use/) confirmed the facts and linked the original Zoom destination. | HTTP 200 with a bot or authentication signal. Access remains unverified. |
| APPR — Leading from the Middle | [Official event and registration page](https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/) confirmed the essential facts in the live recheck. | Confirmed. |

The unresolved live candidates comprised 12 with unconfirmed details, five with unreachable registration and five with registration not found. One missing registration also had unresolved canonical title and schedule conflicts. No observed disqualifier justified treating those cases as cancellations or confirmed rejections. The [sample input](rw50-qualification-sample-input.json) contains each outcome, the retained registration links, source checks, pricing advisories and reason codes.

The seven-event sample generated direct handoff captions of 2,556 and 2,547 characters. Both passed the immutable fact-block checks and the package passed the existing dated reader with its two SHA-256 fingerprints. This was a local replay. The real December 2 handoff ref was left intact. Canonical intake, production schedules and Jarvis tasks were not changed.
