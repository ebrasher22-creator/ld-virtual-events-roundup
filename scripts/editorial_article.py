"""Article rendering and validation for the versioned direct editorial exchange."""
from itertools import groupby
import re

from pipeline import dt

ARTICLE_LIMIT = 125_000
PROSE_FIELDS = ('article_summary', 'opening', 'closing')
DRAFT_FIELDS = {'format_version', 'roundup_identifier', 'editorial_input_sha256', *PROSE_FIELDS}


def event_block(event):
    start = dt(event['start_central'])
    audience = [f"For {', '.join(event['audience'])}"] if event['audience'] else []
    return '\n'.join([
        event['title'], f"Hosted by {event['organizer']}",
        f"{start:%A, %B} {start.day}, {start.year} | {start:%I:%M %p}".replace(' | 0', ' | ')
        + f" {event['central_timezone']} | {event['event_format'].title()} | {event['price_label']}",
        *audience, event['summary'], event['registration_url'],
    ])


def article_fields(payload, draft):
    if (set(draft) != DRAFT_FIELDS or draft['format_version'] != 1
            or any(draft[key] != payload[key] for key in ('roundup_identifier', 'editorial_input_sha256'))):
        raise ValueError('Article draft does not match the qualified input contract')
    for key in PROSE_FIELDS:
        value = draft[key]
        if (not isinstance(value, str) or not value.strip() or len(value) > 2000
                or re.search(r'\d|https?://|www\.|\b(?:free|complimentary|paid|pricing)\b|[$€£]', value, re.I)):
            raise ValueError(f'Invalid article prose in {key}; put event facts in the generated sections')
    events = payload['events']
    ids = [event['event_id'] for event in events]
    eligible = {row['event_id'] for row in payload['qualification_outcomes'] if row['eligible']}
    if len(ids) != len(eligible) or set(ids) != eligible:
        raise ValueError('Article must cover every eligible event exactly once')
    if events != sorted(events, key=lambda event: (dt(event['start_central']), event['event_id'])):
        raise ValueError('Article events are out of chronological order')
    sections = [draft['opening'].strip()]
    for day, rows in groupby(events, key=lambda event: dt(event['start_central']).date()):
        sections.extend([f'{day:%A, %B} {day.day}', *(event_block(row) for row in rows)])
    sections.append(draft['closing'].strip())
    body = '\n\n'.join(sections)
    if len(body) > ARTICLE_LIMIT:
        raise ValueError(f'Article exceeds the {ARTICLE_LIMIT:,}-character publishing ceiling; no events omitted')
    return dict(article_title=payload['required_heading'], article_body=body,
                article_summary=draft['article_summary'].strip(), article_opening=sections[0],
                article_closing=sections[-1], included_events=ids,
                qualification_report=dict(metrics=payload['qualification_recovery'],
                                          exclusions=payload['qualification_exclusions']))


def verify_article(payload, package):
    draft = dict(format_version=1, roundup_identifier=payload['roundup_identifier'],
                 editorial_input_sha256=payload['editorial_input_sha256'],
                 article_summary=package['article_summary'], opening=package['article_opening'],
                 closing=package['article_closing'])
    if any(package.get(key) != value for key, value in article_fields(payload, draft).items()):
        raise ValueError('Article differs from its verified event facts or qualification report')
