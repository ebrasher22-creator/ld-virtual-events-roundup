"""Wednesday preparation: assign weeks -> live registration checks -> generate -> validate -> Jarvis handoff.

Reads canonical records only; never ingests discoveries, approves events or publishes.
"""
import argparse
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from pipeline import ROOT, CENTRAL, read, assign, generate, target, week, dt
from validate_post import validate_output
from jarvis_handoff import inspect

WINDOW_START_HOUR = 7   # 07:00 America/Chicago


def is_wednesday_slot(instant):
    """Exact 07:00 Central hour (kept for compatibility)."""
    local = instant.astimezone(CENTRAL)
    return local.weekday() == 2 and local.hour == 7


def should_run_scheduled(instant, root=ROOT):
    """Allow delayed execution on Wednesday after 07:00 Chicago time."""
    local = instant.astimezone(CENTRAL)
    return (
        local.weekday() == 2 and local.hour >= WINDOW_START_HOUR
        and inspect(root, local.date())['readiness_status'] == 'not_ready_action_required'
    )


def prepare(root=ROOT, day=None, check_registrations=True, fetcher=None, generated_at=None):
    from qualification import run_checks, fetch
    root = Path(root)
    day = day or datetime.now(CENTRAL).date()
    events = assign(root, day)
    if check_registrations:
        label = target(day)
        run_checks(root, [e for e in events if week(dt(e['start_datetime'])) == label], fetcher or fetch, generated_at)
    folder = generate(root, day, generated_at)
    report = read(folder / 'editorial-report.json')
    if report['total_eligible_events_for_target_week']:
        validate_output(root, day)
    return folder


def run_cycle(root, instant, mode, fetcher=None):
    """Prepare in an isolated checkout. Only a validated result may leave it."""
    local = instant.astimezone(CENTRAL)
    day = local.date()
    result = dict(mode=mode, preparation_date=day.isoformat(), roundup_identifier=target(day),
                  started_at=instant.isoformat(), started_after_deadline=local.hour >= 8)
    try:
        if not read(root / 'config/schedule.yml')['wednesday_preparation']['recurring_enabled']:
            raise ValueError('Recurring preparation is disabled')
        if local.weekday() != 2 or local.hour < WINDOW_START_HOUR:
            return dict(result, outcome='skipped_outside_window', reason='Requires Wednesday at or after 07:00 Chicago')
        previous = inspect(root, day)
        if previous['readiness_status'] != 'not_ready_action_required':
            return dict(result, outcome='already_current', generated_at=previous['generated_at'],
                        readiness=previous['readiness_status'])
        # The real generation clock is read after live checks. Tests inject a fixed clock.
        folder = prepare(root, day, fetcher=fetcher, generated_at=instant.isoformat() if fetcher else None)
        report = read(folder / 'editorial-report.json')
        if report['readiness_status'] == 'not_ready_action_required':
            return dict(result, outcome='not_ready', reason='No ready draft', diagnostics=report['editorial_exceptions'],
                        unresolved_events=report['unresolved_events'])
        checked = inspect(root, day)
        if checked['readiness_status'] == 'not_ready_action_required':
            raise ValueError(checked['reason'])
        return dict(result, outcome='generated', generated_at=checked['generated_at'],
                    readiness=checked['readiness_status'])
    except Exception as exc:
        return dict(result, outcome='failed', reason=f'{type(exc).__name__}: {exc}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--as-of', type=date.fromisoformat, help='Local isolated rehearsal or retrospective only')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--scheduled', action='store_true')
    mode.add_argument('--recovery', action='store_true')
    parser.add_argument('--skip-registration-checks', action='store_true', help='Offline/test only')
    parser.add_argument('--diagnostics', type=Path)
    args = parser.parse_args()
    if args.scheduled or args.recovery:
        if args.as_of or args.skip_registration_checks:
            parser.error('Production cycles use the actual Chicago date and live registration checks')
        result = run_cycle(args.root, datetime.now(timezone.utc), 'recovery' if args.recovery else 'scheduled')
        rendered = json.dumps(result, indent=2)
        print(rendered)
        if args.diagnostics:
            args.diagnostics.write_text(rendered + '\n')
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
                for key in ('outcome', 'preparation_date', 'roundup_identifier'):
                    print(f'{key}={result[key]}', file=output)
        raise SystemExit(0 if result['outcome'] in {'generated', 'already_current'} else 1)
    print(prepare(args.root, args.as_of, not args.skip_registration_checks))
