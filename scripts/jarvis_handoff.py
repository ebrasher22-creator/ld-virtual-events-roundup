"""Read-only validation of the current weekly packet before presenting it to Eddie."""
import argparse
from datetime import date, datetime
from pathlib import Path
from pipeline import ROOT, CENTRAL, read, target, dt
from validate_post import validate_output


def inspect(root=ROOT, today=None):
    root = Path(root)
    today = today or datetime.now(CENTRAL).date()
    label = target(today)
    marker = root / 'weeks/current-handoff.json'
    if not marker.is_file():
        return dict(readiness_status='not_ready_action_required', reason='missing_current_handoff', roundup_identifier=label)
    try:
        handoff = read(marker)
        if handoff['roundup_identifier'] != label or handoff['generated_on_local_date'] != today.isoformat():
            raise ValueError('stale_or_wrong_week_handoff')
        folder = validate_output(root, today)
        report = read(folder / 'editorial-report.json')
        if dt(report['generated_at']).astimezone(CENTRAL).date() != today:
            raise ValueError('report_not_generated_today_chicago')
        if report['as_of'] != today.isoformat() or handoff['as_of'] != report['as_of']:
            raise ValueError('incorrect_preparation_date')
        if report['readiness_status'] not in {'ready_for_review', 'ready_with_warnings'}:
            raise ValueError('editorial_report_not_ready')
        for field in ('source_commit', 'canonical_sha256', 'registration_checks_sha256',
                      'publication_approval_status', 'qualification_mode', 'workflow_run_url'):
            if handoff[field] != report[field]:
                raise ValueError(f'handoff_report_mismatch: {field}')
        for field in ('editorial_author', 'editorial_input_sha256'):
            if handoff.get(field) != report.get(field):
                raise ValueError(f'handoff_report_mismatch: {field}')
        if report['artifact_relative_path'] != f'weeks/{label}':
            raise ValueError('incorrect_package_path')
        text = (folder / 'linkedin-post.md').read_text()
        if not (handoff['event_count'] == len(report['events_included']) == report['total_eligible_events_for_target_week'] == report['total_qualified_candidates'] > 0) or handoff['character_counts'] != report['character_counts']:
            raise ValueError('handoff_report_count_mismatch')
        if handoff['generated_at'] != report['generated_at'] or handoff['readiness_status'] != report['readiness_status']:
            raise ValueError('handoff_report_status_mismatch')
        if report['qualification_mode'] != 'automated_no_per_event_human_approval':
            raise ValueError('unexpected_qualification_mode')
        return dict(handoff, actual_characters=len(text), message='Eddie reviews and decides publication; nothing published.')
    except (ValueError, KeyError, OSError, TypeError) as exc:
        return dict(readiness_status='not_ready_action_required', reason=str(exc), roundup_identifier=label)


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--date', type=date.fromisoformat)
    args = parser.parse_args()
    result = inspect(args.root, args.date)
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if result['readiness_status'] == 'not_ready_action_required' else 0)
