# Next Week in L&D

*Connecting learning professionals with opportunities to learn, grow and advance their practice.*

Next Week in L&D is a weekly editorial initiative that helps learning and development professionals find upcoming virtual webinars, workshops, professional learning sessions and industry conversations. Each roundup brings event details and registration links together in one LinkedIn article, making it easier to find sessions worth attending and explore emerging practices.

[Who it’s for](#who-its-for) · [How it works](#how-it-works) · [Guiding principles](#guiding-principles) · [Technology and architecture](#technology-and-architecture) · [About the creator](#about-the-creator)

## Who it’s for

The roundup is for people working in learning and development, instructional design, talent development, organizational development, leadership development, performance improvement, coaching and workforce development.

## How it works

The repository implements the article workflow below. The December 9 handoff demonstrated caption delivery. A complete unattended run that produces and delivers the full article on schedule still awaits verification.

1. **Discover.** ChatGPT and Antigravity independently research upcoming virtual events and submit structured findings to GitHub.
2. **Validate and consolidate.** GitHub Actions checks submissions, consolidates duplicate findings and preserves the source of each record.
3. **Qualify and curate.** The editorial pipeline checks current organizer and registration sources for details such as the date, start time, time zone and virtual format. It excludes events with missing or contradictory essential details and organizes qualified events for the upcoming week.
4. **Develop the article.** AI assists with the summary, introduction and closing question. The article assembler renders event details and registration links from verified records.
5. **Deliver for review.** Jarvis has a package verifier and can prepare copy for review. Eddie Brasher reviews the roundup and publishes it manually on LinkedIn.

### Independent Moda banners

A separate supervised Moda process creates branded 1920 × 1080 article banners from verified editorial information. It runs independently of Jarvis delivery. The repository includes protected PNG and manifest persistence code. Native scheduled Moda access and real-asset storage and readback still await verification. [Moda banner operations](docs/moda-banner.md)

## Guiding principles

- **Accuracy.** Use current primary sources for essential event details.
- **Relevance.** Select opportunities that support the professional development of the intended audience.
- **Transparency.** Preserve source attribution and distinguish confirmed facts from unknowns such as an unverified price.
- **Human oversight.** Keep final editorial decisions and publication with a human editor.
- **Continuous improvement.** Use tests, verification findings and editorial feedback to refine the workflow.

## Technology and architecture

The project is also a practical demonstration of how specialized AI agents, Python and GitHub Actions can support research and editorial work. Independent discovery broadens the search. Automated checks apply consistent rules and preserve an audit trail. Human review keeps publication accountable.

```mermaid
flowchart TD
    chatgpt["ChatGPT discovery"] --> intake["Structured GitHub intake"]
    antigravity["Antigravity discovery"] --> intake
    intake --> consolidate["GitHub Actions validates and consolidates"]
    consolidate --> qualify["Primary-source checks qualify events for the week"]
    qualify --> editorial["AI-assisted article development"]
    editorial --> package["Validated editorial package"]
    package --> jarvis["Jarvis verification and review copy"]
    jarvis --> review["Human editorial review"]
    review --> publish["Manual LinkedIn publication"]
```

| Repository area | Purpose |
| --- | --- |
| [Agent instructions](AGENTS.md) and [role briefs](agents/) | Repository-wide rules and responsibilities for discovery, editorial work and delivery. |
| [Configuration](config/) and [Python scripts](scripts/) | Event qualification rules and implementation for validation, consolidation and editorial preparation. |
| [Tests](tests/) | Regression coverage for intake, source qualification and handoff integrity. |
| [Production operations](docs/production-operations.md), [article standards](agents/production-editorial-standards.md) and [reports](reports/) | Technical procedures, editorial requirements and historical verification evidence. |

## About the creator

Eddie Brasher is a learning and development professional interested in learning strategy, organizational capability, performance-centered design and practical uses of AI. He created Next Week in L&D to help learning professionals find opportunities to develop their practice and to explore how AI can support that work under human oversight. [EddieBrasher.com](https://eddiebrasher.com/)

## Looking ahead

The project will continue to make virtual professional development easier to discover and to document what it learns about responsible AI-assisted research and editorial work.

**Created and maintained by Eddie Brasher.**
