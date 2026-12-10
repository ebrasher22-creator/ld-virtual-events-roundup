"""Read-only banner input and deterministic Moda connector edit planning."""
import argparse
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import re

from direct_editorial import SHA, api, inspect_package, retrieve
from editorial_presentation import heading_for
from pipeline import dt, read

TEMPLATE = 'cvs_2D439EHCSK8C287DPP1VJ37N3S'
THEMES = {
    'AI': r'\b(?:ai|artificial intelligence)\b',
    'Microlearning': r'\b(?:microlearning|mobile learning)\b',
    'Execution': r'\b(?:execution|work redesign|task analysis)\b',
    'Leadership': r'\b(?:leadership|manager enablement|manager coaching)\b',
    'Learning Design': r'\b(?:instructional design|learning experience design)\b',
    'Learning Technology': r'\b(?:learning technology|lms|learning management systems)\b',
    'Talent Development': r'\b(?:talent development|succession planning|people analytics)\b',
}


def metadata(package, instant):
    package = dict(package)
    handoff_commit = package.pop('handoff_commit', None)
    if handoff_commit is not None and not SHA.fullmatch(handoff_commit):
        raise ValueError('Invalid handoff commit')
    if package.get('status') != 'ready':
        raise ValueError(package.get('reason') or 'A ready editorial package is required')
    inspect_package(package, instant)
    if package['format_version'] != 2:
        raise ValueError('A verified article-format package is required')
    events = package['input']['events']
    matches = {
        label: {i for i, event in enumerate(events) if re.search(
            pattern, ' '.join([event['title'], *event['topics']]), re.I)}
        for label, pattern in THEMES.items()
    }
    ranked = sorted((label for label in matches if matches[label]), key=lambda label: -len(matches[label]))
    topics = ranked[:4]
    label = package['roundup_identifier']
    period = heading_for('Next Week in L&D', label).split(' | ', 1)[1]
    identity = package['package_id']
    return dict(roundup_identifier=label, display_date_range=period.upper(), event_count=len(events),
                topics=topics, source_identity=identity, source_commit=package['source_commit'],
                handoff_commit=handoff_commit, verification_status='verified',
                canvas_name=f'Next Week in L&D | Banner | {period} | {identity}')


def edit_program(data, dsl):
    """Replace only the plain content of each named single-paragraph text node."""
    if not re.search(r'^  size\[2\]: 1920,1080$', dsl, re.M):
        raise ValueError('Expected a 1920 × 1080 Moda page')
    wanted = {'date-range': data['display_date_range'], 'count': str(data['event_count']),
              'topics': ' · '.join(data['topics'])}
    edits = []
    for name, value in wanted.items():
        rows = [row for row in re.split(r'(?m)^  - id: ', dsl)[1:]
                if re.search(rf'^      name: {name}$', row, re.M)]
        if len(rows) != 1:
            raise ValueError(f'Expected exactly one node named {name}')
        node = rows[0].splitlines()[0]
        html = re.search(r'^    htmlContent: (<p(?: [^>]+)?>)([^<>]*|<br\s*/?>)(</p>)$', rows[0], re.M)
        if not html or not re.fullmatch(r'[A-Za-z][\w-]*', node):
            raise ValueError(f'Unexpected rich text for {name}')
        current = '' if html[2].startswith('<br') else html[2]
        if escape(value, quote=False) != current:
            want = html[1] + escape(value, quote=False) + html[3]
            edits.append(f'update({json.dumps(node)}, {json.dumps({"html": want}, ensure_ascii=False)});')
    return '\n'.join(edits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-fixture', type=Path, help='Isolated review mode only')
    parser.add_argument('--edit-page', type=Path, help='Fresh Moda page DSL from the cloned canvas')
    args = parser.parse_args()
    instant = datetime.now(timezone.utc)
    if args.review_fixture:
        package = read(args.review_fixture)
        instant = dt(package['generated_at']) + timedelta(seconds=1)
        inspect_package(package, instant)
        if api('compare/' + package['source_commit'] + '...main', '--jq', '.status').strip() not in {'ahead', 'identical'}:
            raise ValueError('Fixture source is outside protected main history')
    else:
        package = retrieve(instant)
    payload = metadata(package, instant)
    if args.review_fixture:
        payload['review_only'] = True
        payload['canvas_name'] += ' | Review'
    if args.edit_page:
        print(edit_program(payload, args.edit_page.read_text(encoding='utf-8')))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
