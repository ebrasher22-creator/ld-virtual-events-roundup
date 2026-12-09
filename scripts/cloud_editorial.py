"""Trusted Wednesday input preparation and data-only Cloud editorial intake."""
import argparse
import base64
import hashlib
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess

from editorial import generate_week, sha_file, source_commit
from editorial_input import POLICY_PATHS, build_input
from jarvis_handoff import inspect
from pipeline import ROOT, CENTRAL, dt, fingerprint, read, target, week, write
from process_intake import GitHubSource
from qualification import CHECKS_PATH, run_checks
from validate_work_caption import check_submission

INPUT_TIMEOUT = timedelta(hours=2)
ACCEPTED = {'generated', 'already_current', 'input_ready', 'input_current'}


def prepare_input(root, instant, fetcher=None):
    day = instant.astimezone(CENTRAL).date()
    events = [event for event in read(root / 'data/canonical-events.json')
              if week(dt(event['start_datetime'])) == target(day)]
    if fetcher is None:
        run_checks(root, events)
        instant = datetime.now(timezone.utc)
    else:
        run_checks(root, events, fetcher, instant.isoformat())
    if instant.astimezone(CENTRAL).date() != day:
        raise ValueError('Input preparation crossed the Chicago date boundary')
    payload = build_input(root, day, instant.isoformat(), source_commit(root))
    if payload['export_status'] != 'ready':
        raise ValueError('No current events passed automatic qualification')
    return {'input': payload, 'registration_checks': read(root / CHECKS_PATH)}


def verify_input(packet, instant):
    payload = packet['input']
    day = instant.astimezone(CENTRAL).date()
    qualified = dt(payload['qualified_at'])
    if (qualified.astimezone(CENTRAL).date() != day or payload['as_of'] != day.isoformat()
            or payload['roundup_identifier'] != target(day) or not timedelta(0) <= instant - qualified <= INPUT_TIMEOUT):
        raise ValueError('Expired or wrong-cycle editorial input')
    unsigned = {key: value for key, value in payload.items() if key != 'editorial_input_sha256'}
    if fingerprint(unsigned) != payload['editorial_input_sha256']:
        raise ValueError('Editorial input checksum mismatch')
    encoded_checks = (json.dumps(packet['registration_checks'], ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    if hashlib.sha256(encoded_checks).hexdigest() != payload['source_versions']['registration_checks_sha256']:
        raise ValueError('Registration check snapshot checksum mismatch')
    if (payload['format_version'] not in {2, 3, 4} or payload['export_status'] != 'ready'
            or payload['qualification_mode'] != 'automated_no_per_event_human_approval'
            or not 0 < len(payload['events']) == payload['constraints']['required_event_count']):
        raise ValueError('Editorial input contract is not ready')
    return payload


def read_submission(source, repo, number):
    pr = source._gh('api', f'repos/{repo}/pulls/{number}')
    head = pr['head']
    match = re.fullmatch(r'editorial/chatgpt-([1-9][0-9]{0,18})-[a-z0-9-]{1,60}', head['ref'])
    if (not match or pr['state'] != 'open' or not pr['draft'] or pr['base']['ref'] != 'main'
            or pr['user']['login'] != repo.split('/')[0] or (head['repo'] or {}).get('full_name') != repo
            or not re.fullmatch(r'[0-9a-f]{40}', head['sha'])):
        raise ValueError('Unauthorized editorial PR, branch, owner, or repository')
    run_id = int(match[1])
    path = f'editorial-submissions/{run_id}/work-submission.json'
    files = source._gh('api', f'repos/{repo}/pulls/{number}/files?per_page=2')
    if pr['changed_files'] != 1 or [(file['filename'], file['status']) for file in files] != [(path, 'added')]:
        raise ValueError('Editorial PR must add only its one submission JSON')
    observed = source._gh('api', f'repos/{repo}/pulls/{number}')
    if observed['head']['sha'] != head['sha'] or observed['changed_files'] != 1:
        raise ValueError('Editorial PR changed during validation; retry with its current head')
    # Read the immutable GitHub contents blob; never fetch, check out or execute PR code.
    draft = source._gh('api', '-H', 'Accept: application/vnd.github.object+json',
                       f'repos/{repo}/contents/{path}?ref={head["sha"]}')
    if draft.get('type') != 'file' or draft.get('encoding') != 'base64' or not 0 < draft['size'] <= 32768:
        raise ValueError('Invalid or oversized editorial submission file')
    return json.loads(base64.b64decode(draft['content'])), dict(pr_number=number, head_sha=head['sha'], input_run_id=run_id)


def packet_path(root, day):
    return root / 'weeks' / target(day) / 'chatgpt-editorial-input-packet.json'


def read_current_packet(root, instant):
    packet = read(packet_path(root, instant.astimezone(CENTRAL).date()))
    payload = verify_input(packet, instant)
    if payload['format_version'] != 2:
        raise ValueError('Protected recovery requires its legacy editorial input format')
    if payload.get('publication_pricing_policy') != 1:
        raise ValueError('Editorial pricing policy changed; request fresh editorial input')
    if sha_file(root / 'data/canonical-events.json') != payload['source_versions']['canonical_sha256']:
        raise ValueError('Canonical data changed; request fresh editorial input')
    if payload['source_versions']['policy_sha256'] != {path: sha_file(root / path) for path in POLICY_PATHS}:
        raise ValueError('Editorial policy changed; request fresh editorial input')
    return packet


def apply_submission(root, instant, packet, draft, provenance):
    payload = verify_input(packet, instant)
    day = instant.astimezone(CENTRAL).date()
    if sha_file(root / 'data/canonical-events.json') != payload['source_versions']['canonical_sha256']:
        raise ValueError('Canonical data changed; request fresh editorial input')
    sha = payload['source_commit']
    if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('Missing trusted input source commit')
    subprocess.run(['git', '-C', str(root), 'merge-base', '--is-ancestor', sha, 'HEAD'], check=True)
    write(root / CHECKS_PATH, packet['registration_checks'])
    authority = build_input(root, day, payload['qualified_at'], sha)
    errors = check_submission(payload, draft, authority)
    if errors:
        raise ValueError('; '.join(errors))
    generate_week(root, day, instant.isoformat(), submission=draft, editorial_input=payload,
                  submission_source=provenance)
    result = inspect(root, day)
    if result['readiness_status'] == 'not_ready_action_required':
        raise ValueError(result['reason'])
    return result


def run(root, instant, mode, repo, number=None):
    local = instant.astimezone(CENTRAL)
    day = local.date()
    state = dict(mode=mode, preparation_date=day.isoformat(), roundup_identifier=target(day),
                 started_at=instant.isoformat(), started_after_deadline=local.hour >= 8)
    if local.weekday() != 2 or local.hour < 6:
        return dict(state, outcome='skipped_outside_window', reason='Cloud editorial requires Wednesday from 06:00 Chicago')
    try:
        existing = inspect(root, day)
        if existing['readiness_status'] != 'not_ready_action_required':
            return dict(state, outcome='already_current', generated_at=existing['generated_at'],
                        editorial_author=existing.get('editorial_author'), readiness=existing['readiness_status'])
        if mode == 'watch':
            return dict(state, outcome='not_ready', reason='Awaiting a valid ChatGPT submission or explicit fallback')
        if mode == 'input':
            try:
                packet = read_current_packet(root, instant)
            except (OSError, ValueError, KeyError, TypeError):
                packet = prepare_input(root, instant)
                packet['input_run_id'] = int(os.environ['GITHUB_RUN_ID'])
                write(packet_path(root, day), packet)
                outcome = 'input_ready'
            else:
                outcome = 'input_current'
            return dict(state, outcome=outcome, input_run_id=packet['input_run_id'],
                        editorial_input_sha256=packet['input']['editorial_input_sha256'])
        source = GitHubSource(repo, root)
        draft, provenance = read_submission(source, repo, number)
        packet = read_current_packet(root, datetime.now(timezone.utc))
        if packet['input_run_id'] != provenance['input_run_id']:
            raise ValueError('Draft references a superseded input run')
        result = apply_submission(root, datetime.now(timezone.utc), packet, draft, provenance)
        return dict(state, outcome='generated', generated_at=result['generated_at'],
                    editorial_author=result['editorial_author'], readiness=result['readiness_status'],
                    submission_pr=number)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        return dict(state, outcome='failed', reason=f'{type(exc).__name__}: {exc}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('input', 'process', 'watch', 'verify'))
    parser.add_argument('--repo')
    parser.add_argument('--pr', type=int)
    parser.add_argument('--packet', type=Path)
    parser.add_argument('--draft', type=Path)
    parser.add_argument('--diagnostics', type=Path)
    args = parser.parse_args()
    instant = datetime.now(timezone.utc)
    if args.mode == 'verify':
        packet = read(args.packet) if args.packet else read_current_packet(ROOT, instant)
        payload = verify_input(packet, instant)
        if payload['source_versions']['canonical_sha256'] != sha_file(ROOT / 'data/canonical-events.json'):
            raise SystemExit('Canonical data changed; request fresh editorial input')
        if args.draft:
            errors = check_submission(payload, read(args.draft), payload)
            if errors:
                raise SystemExit('\n'.join(errors))
        print(json.dumps(dict(roundup_identifier=payload['roundup_identifier'],
                              event_count=len(payload['events']), editorial_input_sha256=payload['editorial_input_sha256'],
                              input_run_id=packet['input_run_id'])))
        raise SystemExit()
    if not args.diagnostics or (args.mode == 'process' and not (args.repo and args.pr and args.pr > 0)):
        parser.error('Missing required diagnostics, packet or PR arguments')
    result = run(ROOT, instant, args.mode, args.repo, args.pr)
    write(args.diagnostics, result)
    print(json.dumps(result))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            for key in ('outcome', 'preparation_date', 'roundup_identifier', 'editorial_author', 'input_run_id'):
                print(f'{key}={result.get(key, "")}', file=output)
    raise SystemExit(0 if result['outcome'] in ACCEPTED else 1)
