# RW51 trusted-organizer qualification audit

December 9, 2026 live comparison using the same 20 canonical candidates from protected main `99f318ae616cc5f38b6761524e601b935494704e`. The original code reproduced four eligible events. The integrated review code verified and included 15, with 13 passing initial verification and two recovered by bounded secondary checks. Five were unresolved. No candidate was classified as a confirmed rejection. The historical December 9 package was read successfully and left intact.

| Event | Reproduced omission | Evidence and review outcome |
|---|---|---|
| FranklinCovey · Execute What Matters Most on the Plant Floor | Event page showed December 16 and the time without a year. The linked EventsCloud registration established the complete schedule, but the old check required the separate event page to pass too. | Verified using the event-specific EventsCloud page and organizer context. Pricing stayed unknown. [Organizer](https://www.franklincovey.com/events/webcast-series/4dx-manufacturing-roundtable/) · [Registration](https://na.eventscloud.com/ereg/newreg.php?eventid=900063) |
| iSpring · Training on the Clock | Canonical December 15 failed the date check. The live page displays December 22 at 5:00 p.m. AEDT, while its event structured data gives December 22 at 5:00 p.m. with an explicit `-06:00` offset. | Needs review. Both current observations support December 22, which falls in RW52, but describe different instants. No organizer evidence established whether this was a reschedule or intake error. [Organizer](https://www.ispringsolutions.com/webinars/training-on-the-clock) |
| Learning Guild · Microlearning + Mobile | Visible virtual event header gave December 15, Eastern time and “Free” without a year. The old checker missed this schedule. | Verified against the event-specific structured start and official event route. The trusted event header has an explicit standalone “Free” label. [Organizer and registration](https://www.learningguild.com/event/microlearning-mobile-a-winning-combination) |
| Training Magazine Network · Before You Train for It, Rewire It | The previous timezone check missed the spelled-out Pacific and Eastern zones. | Verified from December 15, 12 p.m. Pacific and 3 p.m. Eastern, with the event-specific registration route and explicit “Cost $0 (Free).” [Organizer and registration](https://www.trainingmagnetwork.com/events/4639) |
| Chief Learning Officer · What Employees Want From Their Leaders | Visible schedule was insufficient for the old parser and RingCentral returned a shell without the event facts. | Verified with official event metadata and the organizer's link to the equivalent RingCentral event route. Tracking parameters are preserved in the article. [Organizer](https://www.chieflearningofficer.com/event/what-employees-want-from-their-leaders-insights-from-hogans-global-research/) |

## Controlled iSpring correction

Confirm the exact start instant with the organizer or an official registration confirmation before proposing a separate, reviewed canonical resolution. Preserve the original December 15 submission and evidence and bind the correction to the existing event identity. Capture the organizer evidence and prior and corrected schedule, assign the corrected record to RW52, and rerun qualification against the changed facts. The conflicting offsets prevent an exact correction today.

## Unresolved RW51 candidates

- DU Live: How Curated Content Helps L&D Move Faster — registration_check:event_details_unconfirmed
- #iSpringNetEvent Christmas Edition: Your 2027 L&D Wishlist — registration_check:event_details_unconfirmed
- Beyond Productivity: The Cost of Careless AI Use — registration_check:event_details_unconfirmed
- Training on the Clock: How L&D Teams Keep Shift Workers Up to Speed — registration_check:conflicting_official_schedule
- Mandatory Training: A Live Course-Building Workshop — registration_check:conflicting_official_schedule

## Article sample and integrity

The [complete sample article](rw51-linkedin-article-sample.md) lists all 15 verified events. It contains 9,054 body characters. The article was assembled and checked locally against the same reader integrity function used after GitHub retrieval. The sample was generated from review revision `fcaba68e383b6cdbde3bc44a540ba24a9a5efb3a`. It was never written to a dated production handoff ref.

- Article input SHA-256 `8a8a964953c629b7e39579acc7ee3b3a3c866f36ec3a201c242f74f17c87e734`
- Sample package SHA-256 `679bf28695ba67083e0385e721de3e719cc5ed3bc99bfb95c13155b96d109d60`
- Historical December 9 ready commit read through the revised CLI `cecfee061905bc88c675f946ea4107e8873fca93`
- Local validation suite, intake and draft validators, and isolated smoke passed. The future-week regression covers 20 verified events.
- Native Jarvis article display awaits review and integration. No production tasks were changed.
