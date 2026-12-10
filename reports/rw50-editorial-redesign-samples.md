# RW50 editorial redesign samples

These are review samples for December 6–12, 2026. The existing handoff is preserved. The four-event comparison uses the December 2 package and current official source checks. The seven-event stress sample adds the three independently verified events from PR #36’s prior RW50 recovery replay.

| Caption | Existing four-event package | Proposed four-event version | Seven-event stress sample |
| --- | ---: | ---: | ---: |
| Full | 2,118 | 1,898 | 2,844 |
| Compact | 1,951 | 1,460 | 2,259 |

## What changed

- The heading gives the week in reader-friendly dates. The opening connects the actual training, coaching, leadership and recruiting decisions. The closing gives readers a question they can answer from their own work.
- Articulate is explicitly a product demonstration. AMA is virtual training for marketing managers, with $125 member and $250 nonmember rates. APPR remains a pretrial-services webinar. Seramount is a roundtable and its exact event page currently labels it free.
- Every protected fact has one field. Full and compact blocks have different relevance text while preserving the same dates, Central time, prices, audiences and exact registration URLs.
- The seven-event full sample is slightly above the 2,800-character working target and within the 3,000-character limit. The compact alternative leaves more space. At higher counts, the selector shortens descriptions before omitting entries, and retains omitted verified IDs in the input.

## Source and validation evidence

- [Immutable December 2 package](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/blob/7501e76294bf372048e97d0e56ecfa42936371b7/editorial-handoff.json)
- [Articulate](https://www.articulate.com/resources/videos/discover-nova/) · [AMA](https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/) · [APPR](https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/) · [Seramount](https://seramount.com/events/is-your-recruiting-process-still-fair/)
- [Seven verified events and source evidence](https://github.com/ebrasher22-creator/ld-virtual-events-roundup/blob/feature/qualification-recovery/reports/rw50-qualification-sample-input.json)
- Both redesigned packages passed local assembly and the direct reader, including both SHA-256 checks. Four-event package ID `ec195cf7ed7dd7326baa736ad6605f59d557dda75c0a058da049ca0c7178ff37`. Seven-event package ID `8b6994463dcd754d4592a3bf20816e04a99d8959e120b91140c570b3decd924e`. Neither sample was pushed to a handoff ref.
- The v3 contract applies to direct editorial production after approval and merge. The v2 reader and manual recovery remain compatible with historical packages. Qualification PR #36 remains separate. Its editorial input changes overlap this branch and should be reconciled before the second merge.

## Existing four-event full caption

```text
Next Week in L&D | 2026-12-06 to 2026-12-12

Where would a better design decision make the biggest difference in your work? This roundup moves from building training to developing leaders and assessing talent. Pick the session that speaks to a decision you are making now.

Meet Nova: The AI Agent Built for Training
Hosted by Articulate
Tue, Dec 8, 2026 | 1:00 PM CST | Pricing not listed
Live 30-minute Articulate webinar demonstrating Nova, Articulate's AI agent for workplace training, covering custom avatar-led video generation, course translation into 80+ languages, Frontline training kit creation…
https://www.articulate.com/resources/videos/discover-nova/

Elevating Your Leadership Style from Good to Great
Hosted by American Marketing Association
Wed, Dec 9, 2026 | 10:00 AM CST | Paid (price on registration page)
A 1.5-hour virtual leadership training session centered on The Elevation Cycle framework to help leaders develop people around them, align cross-functional priorities, and elevate team performance.
https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/

Leading from the Middle: Developing Staff and Future Leaders
Hosted by Advancing Pretrial Policy and Research (APPR)
Wed, Dec 9, 2026 | 1:00 PM CST | Free
Webinar presented by Advancing Pretrial Policy and Research (APPR) and NAPSA equipping middle managers and supervisors to coach staff, deliver meaningful feedback, and build leadership capacity and growth pathways.
https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/

Is Your Recruiting Process Still Fair?
Hosted by Seramount
Thu, Dec 10, 2026 | 11:00 AM CST | Pricing not listed
Closed-door virtual roundtable for talent acquisition and inclusion leaders evaluating how new recruiting technologies, high application volumes, and leaner teams affect fair talent assessment and 2027 hiring priorities.
https://seramount.com/events/is-your-recruiting-process-still-fair/

What question would you bring to one of these sessions?

#LearningAndDevelopment #InstructionalDesign #ContinuousLearning
```

## Existing four-event compact caption

```text
Next Week in L&D | 2026-12-06 to 2026-12-12

Building training, coaching managers, or reviewing how you assess talent? Choose the session that fits the work on your desk.

Meet Nova: The AI Agent Built for Training
Hosted by Articulate
Tue, Dec 8, 2026 | 1:00 PM CST | Pricing not listed
Live 30-minute Articulate webinar demonstrating Nova, Articulate's AI agent for workplace training, covering custom avatar-led video generation, course translation into 80+ languages, Frontline training kit creation…
https://www.articulate.com/resources/videos/discover-nova/

Elevating Your Leadership Style from Good to Great
Hosted by American Marketing Association
Wed, Dec 9, 2026 | 10:00 AM CST | Paid (price on registration page)
A 1.5-hour virtual leadership training session centered on The Elevation Cycle framework to help leaders develop people around them, align cross-functional priorities, and elevate team performance.
https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/

Leading from the Middle: Developing Staff and Future Leaders
Hosted by Advancing Pretrial Policy and Research (APPR)
Wed, Dec 9, 2026 | 1:00 PM CST | Free
Webinar presented by Advancing Pretrial Policy and Research (APPR) and NAPSA equipping middle managers and supervisors to coach staff, deliver meaningful feedback, and build leadership capacity and growth pathways.
https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/

Is Your Recruiting Process Still Fair?
Hosted by Seramount
Thu, Dec 10, 2026 | 11:00 AM CST | Pricing not listed
Closed-door virtual roundtable for talent acquisition and inclusion leaders evaluating how new recruiting technologies, high application volumes, and leaner teams affect fair talent assessment and 2027 hiring priorities.
https://seramount.com/events/is-your-recruiting-process-still-fair/

Which session would help with a decision you are making?
```

## Proposed four-event full caption

```text
Next Week in L&D | December 6–12, 2026

AI-supported training, staff coaching, and fair hiring raise a shared question: how do you improve the way people work while keeping judgment with the people doing it? This week’s sessions offer distinct places to start.

Meet Nova: The AI Agent Built for Training
Articulate | Tue, Dec 8, 2026 | 1:00 PM CST
Format: Live product demonstration
Pricing: Pricing not listed
Explore AI-supported training creation, including avatar-led video and course translation.
https://www.articulate.com/resources/videos/discover-nova/

Elevating Your Leadership Style from Good to Great
American Marketing Association | Wed, Dec 9, 2026 | 10:00 AM CST
Format: Virtual training
Audience: Marketing managers
Pricing: Paid: $125 members / $250 nonmembers
Consider how marketing managers can set clearer priorities and build alignment across teams.
https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/

Leading from the Middle: Developing Staff and Future Leaders
Advancing Pretrial Policy and Research (APPR) | Wed, Dec 9, 2026 | 1:00 PM CST
Format: Webinar
Audience: Pretrial services supervisors
Pricing: Free
Explore coaching and feedback practices for developing staff and future leaders in pretrial services.
https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/

Is Your Recruiting Process Still Fair?
Seramount | Thu, Dec 10, 2026 | 11:00 AM CST
Format: Professional roundtable
Audience: Talent acquisition and inclusion leaders
Pricing: Free
Discuss how changes to recruiting tools and processes can affect fair access and opportunity.
https://seramount.com/events/is-your-recruiting-process-still-fair/

Where would you change a practice in training, leadership, or recruiting this week?

#LearningAndDevelopment #TalentDevelopment #LeadershipDevelopment #InstructionalDesign
```

## Proposed four-event compact caption

```text
Next Week in L&D | December 6–12, 2026

Explore AI training tools, staff coaching, leadership alignment, and fair hiring.

Meet Nova: The AI Agent Built for Training
Articulate | Tue, Dec 8, 2026 | 1:00 PM CST
Format: Live product demonstration
Pricing: Pricing not listed
See AI-supported training creation in action.
https://www.articulate.com/resources/videos/discover-nova/

Elevating Your Leadership Style from Good to Great
American Marketing Association | Wed, Dec 9, 2026 | 10:00 AM CST
Format: Virtual training
Audience: Marketing managers
Pricing: Paid: $125 members / $250 nonmembers
Explore priorities and cross-team alignment.
https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/

Leading from the Middle: Developing Staff and Future Leaders
Advancing Pretrial Policy and Research (APPR) | Wed, Dec 9, 2026 | 1:00 PM CST
Format: Webinar
Audience: Pretrial services supervisors
Pricing: Free
Examine coaching and feedback in pretrial services.
https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/

Is Your Recruiting Process Still Fair?
Seramount | Thu, Dec 10, 2026 | 11:00 AM CST
Format: Professional roundtable
Audience: Talent acquisition and inclusion leaders
Pricing: Free
Examine fair access as recruiting practices change.
https://seramount.com/events/is-your-recruiting-process-still-fair/

Where could you change a recruiting or coaching practice?
```

## Seven-event stress sample full caption

```text
Next Week in L&D | December 6–12, 2026

Designing accessible learning, facilitating groups, and developing managers call for different kinds of practice. This week’s sessions give you a way to focus on the capability closest to your work.

Human Skills at Work: Employee Learning Week Virtual Series
Ann Arbor ATD | Tue, Dec 8, 2026 | 11:00 AM CST
Format: Live virtual session
Pricing: Paid: $20.00
Three separate one-hour sessions explore connection, managing pressure, and psychological safety at work.
https://www.a2atd.org/event-6853470/Registration

Meet Nova: The AI Agent Built for Training
Articulate | Tue, Dec 8, 2026 | 1:00 PM CST
Format: Live product demonstration
Pricing: Pricing not listed
Explore AI-supported training creation, including avatar-led video and course translation.
https://www.articulate.com/resources/videos/discover-nova/

Supporting Accessibility through Copyright and Fair Use
Online Learning Consortium | Tue, Dec 8, 2026 | 3:00 PM CST
Format: Live virtual session
Pricing: Pricing not listed
The session covers Digital accessibility and Instructional design.
https://us06web.zoom.us/webinar/register/WN_mPxEtYGwTV-xiZ6qvsk_kg

Elevating Your Leadership Style from Good to Great
American Marketing Association | Wed, Dec 9, 2026 | 10:00 AM CST
Format: Virtual training
Audience: Marketing managers
Pricing: Paid: $125 members / $250 nonmembers
Consider how marketing managers can set clearer priorities and build alignment across teams.
https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/

Leading from the Middle: Developing Staff and Future Leaders
Advancing Pretrial Policy and Research (APPR) | Wed, Dec 9, 2026 | 1:00 PM CST
Format: Webinar
Audience: Pretrial services supervisors
Pricing: Free
Explore coaching and feedback practices for developing staff and future leaders in pretrial services.
https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/

Is Your Recruiting Process Still Fair?
Seramount | Thu, Dec 10, 2026 | 11:00 AM CST
Format: Professional roundtable
Audience: Talent acquisition and inclusion leaders
Pricing: Free
Discuss how changes to recruiting tools and processes can affect fair access and opportunity.
https://seramount.com/events/is-your-recruiting-process-still-fair/

Intro to Facilitating Groups: The Basics
Leadership Strategies | Thu, Dec 10, 2026 | 12:00 PM CST
Format: Live virtual session
Pricing: Pricing not listed
Live introduction to group facilitation, meeting preparation and participant engagement techniques.
https://watch.getcontrast.io/register/leadership-strategies-2026-webinars-intro-to-facilitating-groups-the-basics-b272120c

Which accessibility, facilitation, or leadership practice would you revisit in your work?

#LearningAndDevelopment #LeadershipDevelopment
```

## Seven-event stress sample compact caption

```text
Next Week in L&D | December 6–12, 2026

Choose a focus: accessibility, facilitation, or leadership development.

Human Skills at Work: Employee Learning Week Virtual Series
Ann Arbor ATD | Tue, Dec 8, 2026 | 11:00 AM CST
Format: Live virtual session
Pricing: Paid: $20.00
The listed start is the first session.
https://www.a2atd.org/event-6853470/Registration

Meet Nova: The AI Agent Built for Training
Articulate | Tue, Dec 8, 2026 | 1:00 PM CST
Format: Live product demonstration
Pricing: Pricing not listed
See AI-supported training creation in action.
https://www.articulate.com/resources/videos/discover-nova/

Supporting Accessibility through Copyright and Fair Use
Online Learning Consortium | Tue, Dec 8, 2026 | 3:00 PM CST
Format: Live virtual session
Pricing: Pricing not listed
https://us06web.zoom.us/webinar/register/WN_mPxEtYGwTV-xiZ6qvsk_kg

Elevating Your Leadership Style from Good to Great
American Marketing Association | Wed, Dec 9, 2026 | 10:00 AM CST
Format: Virtual training
Audience: Marketing managers
Pricing: Paid: $125 members / $250 nonmembers
Explore priorities and cross-team alignment.
https://www.ama.org/events/virtual-training/elevating-your-leadership-style-from-good-to-great/

Leading from the Middle: Developing Staff and Future Leaders
Advancing Pretrial Policy and Research (APPR) | Wed, Dec 9, 2026 | 1:00 PM CST
Format: Webinar
Audience: Pretrial services supervisors
Pricing: Free
Examine coaching and feedback in pretrial services.
https://www.advancingpretrial.org/event/leading-from-the-middle-developing-staff-and-future-leaders/

Is Your Recruiting Process Still Fair?
Seramount | Thu, Dec 10, 2026 | 11:00 AM CST
Format: Professional roundtable
Audience: Talent acquisition and inclusion leaders
Pricing: Free
Examine fair access as recruiting practices change.
https://seramount.com/events/is-your-recruiting-process-still-fair/

Intro to Facilitating Groups: The Basics
Leadership Strategies | Thu, Dec 10, 2026 | 12:00 PM CST
Format: Live virtual session
Pricing: Pricing not listed
The session covers Facilitation and Training delivery.
https://watch.getcontrast.io/register/leadership-strategies-2026-webinars-intro-to-facilitating-groups-the-basics-b272120c

Where could you improve access or feedback?
```
