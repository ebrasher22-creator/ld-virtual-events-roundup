"""Versioned, evidence-bound presentation for the direct editorial exchange."""
from datetime import date
import hashlib
import re

from pipeline import read, url
from qualification import CHECKS_PATH, page_text

PRESENTATION_PATH = 'config/editorial-presentations.yml'
WORD = re.compile(r"[\w]+", re.UNICODE)
STOP = {'about', 'also', 'from', 'with', 'this', 'that', 'your', 'what', 'will', 'have',
        'more', 'could', 'into', 'their', 'event', 'session', 'explore'}


def heading_for(name, label):
    start, end = map(date.fromisoformat, label.split('_', 1)[1].split('_to_'))
    first = f'{start:%B} {start.day}'
    if (start.year, start.month) == (end.year, end.month):
        period = f'{first}–{end.day}, {end.year}'
    elif start.year == end.year:
        period = f'{first}–{end:%B} {end.day}, {end.year}'
    else:
        period = f'{first}, {start.year}–{end:%B} {end.day}, {end.year}'
    return f'{name} | {period}'


def observe_fetch(root, fetcher):
    """Capture safe, short reviewed excerpts from the same live fetch used by qualification."""
    path = root / PRESENTATION_PATH
    entries = read(path).get('events', {}) if path.is_file() else {}
    by_url = {}
    for event_id, spec in entries.items():
        by_url.setdefault(url(spec['source_url']), []).append((event_id, spec))
    observed = {}

    def fetch(target):
        result = fetcher(target)
        for event_id, spec in by_url.get(url(target), []):
            if result['status'] != 200 or url(result['final_url']) != url(spec['source_url']):
                continue
            body = result['body']
            text = ' '.join(page_text(body).split()).casefold()
            claims = {quote for quote in spec['evidence'] + spec.get('pricing', {}).get('evidence', [])
                      if ' '.join(quote.split()).casefold() in text}
            observed[event_id] = dict(source_url=spec['source_url'], page_sha256=hashlib.sha256(body.encode()).hexdigest(),
                                      excerpts=sorted(claims))
        return result

    return fetch, observed


def attach_observations(root, observed):
    from pipeline import write
    path = root / CHECKS_PATH
    checks = read(path)
    for event_id, observation in observed.items():
        if event_id in checks and any(page.get('page_sha256') == observation['page_sha256']
                                     for page in checks[event_id]['pages']):
            checks[event_id]['editorial_presentation'] = observation
    write(path, checks)


def terms(text):
    return {word for word in WORD.findall(text.casefold()) if len(word) >= 4 and word not in STOP}


def sentence_from_summary(event, limit):
    summary = ' '.join(event['summary'].split())
    candidates = re.split(r'(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<=[.!?])\s+', summary)
    for value in candidates:
        if 15 <= len(value) <= limit and value.endswith(('.', '!', '?')) and not value.endswith(('…', '...')):
            return value
    if 15 <= len(summary) < limit and not summary.endswith(('…', '...')):
        return summary.rstrip() + '.'
    topics = [topic for topic in event['topics'] if topic.strip() and len(topic) < 40 and not re.search(r'[.!?…]', topic)]
    for count in range(min(2, len(topics)), 0, -1):
        value = 'The session covers ' + ' and '.join(topics[:count]) + '.'
        if len(value) <= limit:
            return value
    return ''


def apply_presentation(payload, rules, brand, specs, eligible_ids):
    """Materialize exact full/compact blocks and retain the IDs of every qualified event."""
    from editorial import central_time
    options = rules['direct_presentation']
    heading = heading_for(brand['name'], payload['roundup_identifier'])
    events = []
    reductions = []
    for event in payload['events']:
        event = dict(event)
        spec = specs.get(event['event_id'], {})
        check = event.get('registration_evidence', {})
        observed = check.get('editorial_presentation', {})
        excerpts = set(observed.get('excerpts', []))
        trusted = bool(spec) and observed.get('source_url') == spec['source_url'] and any(
            page.get('page_sha256') == observed.get('page_sha256') and page.get('page_sha256')
            for page in check.get('pages', []))
        reviewed = spec if trusted and set(spec['evidence']) <= excerpts else {}
        price = reviewed.get('pricing', {})
        conflicting_price = any(item['event_id'] == event['event_id'] and
                                'conflicting_pricing_reports' in item['warnings']
                                for item in payload['editorial_advisories'].get('pricing', []))
        if price and not conflicting_price and set(price['evidence']) <= excerpts and event['price_label'] in {
                'Pricing not listed', 'Paid (price on registration page)', 'Free'}:
            event['price_label'] = price['display']
        event['session_format'] = reviewed.get(
            'format', 'Hybrid (virtual access)' if event['event_format'] == 'hybrid' else 'Live virtual session')
        if reviewed.get('audience'):
            event['intended_audience'] = reviewed['audience']
        full = reviewed.get('full') or sentence_from_summary(event, options['full_description_limit'])
        compact = reviewed.get('compact') or sentence_from_summary(event, options['compact_description_limit'])
        if compact == full:
            compact = ''
        facts = [event['title'], f"{event['organizer']} | {central_time(event)}",
                 'Format: ' + event['session_format']]
        if event.get('intended_audience'):
            facts.append('Audience: ' + event['intended_audience'])
        facts.append('Pricing: ' + event['price_label'])
        event['caption_blocks'] = {
            version: '\n'.join(facts + ([description] if description else []) + [event['registration_url']])
            for version, description in [('full', full), ('compact', compact)]
        }
        reductions.append((event, '\n'.join(facts + [event['registration_url']])))
        event['theme_terms'] = sorted(terms(' '.join([event['title'], full, *event['topics']])))
        events.append(event)

    def block_length(version):
        return len('\n\n'.join([heading, *(e['caption_blocks'][version] for e in events)]))

    limit = rules['linkedin_max_characters'] - options['prose_reserve']
    reductions.sort(key=lambda pair: len(pair[0]['caption_blocks']['full']) -
                    len(pair[0]['caption_blocks']['compact']), reverse=True)
    for event, minimal in reductions:
        if max(block_length('full'), block_length('compact')) <= limit:
            break
        blocks = event['caption_blocks']
        if blocks['compact'] != minimal:
            blocks.update(full=blocks['compact'], compact=minimal)
    while events and max(block_length('full'), block_length('compact')) > limit:
        events.pop()
    selected = {event['event_id'] for event in events}
    listed = {event['event_id'] for event in events if event['price_label'] != 'Pricing not listed'}
    advisories = dict(payload['editorial_advisories'], below_target=len(events) < rules['target_min'])
    if 'pricing' in advisories:
        pricing_notes = []
        for entry in advisories['pricing']:
            if entry['event_id'] not in selected:
                continue
            warnings = [warning for warning in entry['warnings']
                        if warning != 'pricing_not_listed' or entry['event_id'] not in listed]
            if warnings:
                pricing_notes.append(dict(entry, warnings=warnings))
        advisories['pricing'] = pricing_notes
    return dict(payload, format_version=3, required_heading=heading, events=events,
                export_status='ready' if events else 'blocked',
                qualified_event_ids=eligible_ids,
                unselected_qualified_event_ids=[event_id for event_id in eligible_ids
                                               if event_id not in selected],
                editorial_advisories=advisories,
                brand=dict(payload['brand'], suggested_hashtags=brand['direct_hashtags']),
                constraints=dict(payload['constraints'], maximum_hashtags=options['maximum_hashtags'],
                                 required_event_count=len(events),
                                 required_fact_blocks='Use the exact caption_blocks.full or caption_blocks.compact for the corresponding caption.'))
