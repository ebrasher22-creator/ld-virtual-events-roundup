"""Validate generated captions against current canonical records, live checks and automated qualification."""
import argparse
from datetime import date, datetime, time as clock
from pathlib import Path
from pipeline import ROOT, CENTRAL, read, target, dt, fingerprint
from editorial import evaluate_week, sha_file, central_time, compose
from qualification import CHECKS_PATH


def validate_output(root=ROOT, day=None):
    root = Path(root)
    day = day or datetime.now(CENTRAL).date()
    label = target(day)
    folder = root / 'weeks' / label
    report = read(folder / 'editorial-report.json')
    if report['roundup_identifier'] != label or report['publication_approval_status'] != 'awaiting_final_human_review':
        raise ValueError('Incorrect week or publication approval status')
    if sha_file(root / 'data/canonical-events.json') != report['canonical_sha256'] or sha_file(root / CHECKS_PATH) != report['registration_checks_sha256']:
        raise ValueError('Source data changed after generation')
    expected, _, outcomes = evaluate_week(root, label, dt(report['generated_at']), datetime.combine(date.fromisoformat(report['as_of']), clock(0, 0), tzinfo=CENTRAL))
    if [e['event_id'] for e in expected] != [e['event_id'] for e in report['events_included']]:
        raise ValueError('Generated membership differs from automatically qualified target-week events')
    if report['editorial_exceptions'] or not report['within_character_limit']:
        raise ValueError('Unresolved editorial exception')
    author = report.get('editorial_author', 'deterministic_fallback')
    if author == 'chatgpt_primary':
        from editorial_input import build_input
        from validate_work_caption import check_submission
        payload = read(folder / 'chatgpt-editorial-input.json')
        submission = read(folder / 'chatgpt-submission.json')
        prepared = dt(payload['qualified_at'])
        generated = dt(report['generated_at'])
        if (payload['as_of'] != day.isoformat() or prepared.astimezone(CENTRAL).date() != day
                or not 0 <= (generated - prepared).total_seconds() <= 7200):
            raise ValueError('ChatGPT input freshness mismatch')
        if (payload['editorial_input_sha256'] != report['editorial_input_sha256']
                or fingerprint(submission) != report['editorial_submission_sha256']):
            raise ValueError('Editorial proof checksum mismatch')
        authority = build_input(root, day, payload['qualified_at'], payload['source_commit'])
        if [event['event_id'] for event in authority['events']] != [event['event_id'] for event in expected]:
            raise ValueError('Qualification changed since input preparation')
        errors = check_submission(payload, submission, authority)
        if errors:
            raise ValueError('; '.join(errors))
        expected_text = {'full': submission['full_caption'], 'compact': submission['compact_caption']}
    elif author == 'deterministic_fallback':
        chosen, compact = compose(root, read(root/'config/branding.yml'), read(root/'config/editorial-rules.yml'), label, expected)
        expected_text = {'full': chosen[1], 'compact': compact}
    else:
        raise ValueError('Unknown editorial author')
    outcomes_by_id = {outcome['event_id']: outcome for outcome in outcomes}
    for filename, key in [('linkedin-post.md', 'full'), ('linkedin-post-compact.md', 'compact')]:
        text = (folder / filename).read_text()
        if text != expected_text[key]:
            raise ValueError('Caption differs from the qualified template, descriptions or pricing')
        if len(text) != report['character_counts'][key] or len(text) > report['character_counts']['limit']:
            raise ValueError('Character count or limit mismatch')
        last = -1
        for e in expected:
            for part in (e['title'], e['organizer'], outcomes_by_id[e['event_id']]['registration_destination'], central_time(e), outcomes_by_id[e['event_id']]['pricing_label']):
                if part not in text:
                    raise ValueError(f'Essential event detail missing for {e["event_id"]}: {part}')
            position = text.find(e['title'])
            if position < last:
                raise ValueError('Events are not in chronological order')
            last = position
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--as-of', type=date.fromisoformat)
    args = parser.parse_args()
    print(validate_output(args.root, args.as_of))
