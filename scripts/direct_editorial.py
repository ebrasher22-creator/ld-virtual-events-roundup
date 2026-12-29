"""Prepare a qualified editorial packet and exchange it on data-only dated refs."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from uuid import UUID

from discovery_receipts import AGENTS, cycle_receipt, read_receipts
from cloud_editorial import INPUT_TIMEOUT, verify_input
from editorial_article import article_fields, verify_article
from editorial import REPOSITORY, sha_file
from editorial_input import POLICY_PATHS, build_input
from editorial_presentation import PRESENTATION_PATH, attach_observations, observe_fetch
from pipeline import CENTRAL, ROOT, dt, fingerprint, read, target, week, write
from qualification import CHECKS_PATH, fetch, run_checks
from validate_work_caption import check_caption, check_submission

PACKAGE = 'editorial-handoff.json'
SHA = re.compile(r'[0-9a-f]{40}')


def git(root, *args, env=None, data=None):
    return subprocess.run(['git', '-C', str(root), *args], env=env, input=data,
                          text=True, check=True, capture_output=True).stdout.strip()


def api(endpoint, *options, missing=False):
    result = subprocess.run(['gh', 'api', *options, f'repos/{REPOSITORY}/{endpoint}'],
                            text=True, capture_output=True)
    if missing and result.returncode and '(HTTP 404)' in result.stderr:
        return None
    if result.returncode:
        raise RuntimeError(f'GitHub read failed for {endpoint}: {result.stderr.strip()}')
    return result.stdout


def intake_state(root, day, open_prs):
    tuesday = (day - timedelta(days=1)).isoformat()
    canonical = read(root / 'data/canonical-events.json')
    represented = {submission['sha256'] for event in canonical for submission in event['submissions']}
    reports = [read(path) for path in (root / 'reports/intake-processing').glob('*.json')
               if path.name != 'latest.json']
    receipts = read_receipts(root)
    result = {}
    for agent in AGENTS:
        prefix = f'intake/{agent}-{tuesday}'
        accepted = {}
        failed = set()
        for report in sorted(reports, key=lambda value: value['processed_at']):
            for pr in report['pull_requests']:
                if pr['agent'] != agent or not pr['branch'].startswith(prefix):
                    continue
                if pr['outcome'] in {'accepted', 'already_processed'}:
                    accepted[pr['number']] = pr['files']
                    failed.discard(pr['number'])
                elif pr['outcome'] in {'quarantined', 'rejected'}:
                    failed.add(pr['number'])
        observed = sorted(pr['number'] for pr in open_prs if pr['head']['ref'].startswith(prefix))
        pending = [number for number in observed if number not in accepted and number not in failed]
        issues = []
        for number, files in accepted.items():
            for entry in files:
                path = root / entry['file']
                if sha_file(path) != entry['sha256']:
                    issues.append(f'PR {number}: accepted intake bytes missing or changed')
                    continue
                unmatched = sum(fingerprint(raw) not in represented for raw in read(path))
                if unmatched:
                    issues.append(f'PR {number}: {unmatched} records lack canonical provenance')
        receipt = cycle_receipt(receipts, agent, day)
        outcome = 'accepted_persisted' if accepted and not issues else 'execution_not_observed'
        if receipt and receipt['outcome'] == 'completed_zero':
            if accepted or pending or failed:
                issues.append('Zero-result receipt conflicts with submission activity')
            else:
                outcome = 'completed_zero'
        elif not accepted:
            if receipt:
                outcome = 'execution_failed'
                issues.append('Discovery execution failed')
            else:
                issues.append('No accepted Tuesday submission in this main snapshot')
        if failed and not accepted:
            outcome = 'validation_or_ingestion_failed'
            issues.append('Failed Tuesday intake PRs: ' + ', '.join(map(str, sorted(failed))))
        if pending:
            outcome = 'pending_persistence'
            issues.append('Unprocessed Tuesday PRs: ' + ', '.join(map(str, pending)))
        if accepted and issues and not pending:
            outcome = 'validation_or_ingestion_failed'
        result[agent] = dict(accepted_prs=sorted(accepted), pending_prs=pending, issues=issues, outcome=outcome, failed_prs=sorted(failed))
        if receipt:
            result[agent]['receipt_sha256'] = receipt['sha256']
            result[agent]['execution_id'] = receipt['execution_id']
    return result


def open_intake_prs():
    rows = api('pulls?state=open&base=main&per_page=100', '--paginate', '--jq',
               '.[] | select(.head.ref | startswith("intake/")) | {number,head:{ref:.head.ref}}')
    return [json.loads(row) for row in rows.splitlines()]


def prepare(root, instant, open_prs, fetcher=None, *, article=False):
    day = instant.astimezone(CENTRAL).date()
    if day.weekday() != 2:
        raise ValueError('Direct editorial preparation requires the actual Chicago Wednesday')
    source = git(root, 'rev-parse', 'HEAD')
    intake = intake_state(root, day, open_prs)
    state = dict(source_commit=source, roundup_identifier=target(day), editorial_date=day.isoformat(),
                 intake=intake, status='incomplete')
    if any(agent['issues'] for agent in intake.values()):
        return dict(state, reason='Tuesday intake is incomplete')
    with TemporaryDirectory() as scratch:
        isolated = Path(scratch)
        for path in ('data/canonical-events.json', *POLICY_PATHS, PRESENTATION_PATH):
            if path == PRESENTATION_PATH and not (root / path).is_file():
                continue
            dest = isolated / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((root / path).read_bytes())
        events = [e for e in read(isolated / 'data/canonical-events.json')
                  if week(dt(e['start_datetime'])) == state['roundup_identifier']]
        presentation_fetch, observed = observe_fetch(isolated, fetcher or fetch)
        if fetcher is None:
            run_checks(isolated, events, presentation_fetch)
            instant = datetime.now(timezone.utc)
        else:
            run_checks(isolated, events, presentation_fetch, instant.isoformat())
        if instant.astimezone(CENTRAL).date() != day:
            raise ValueError('Qualification crossed the editorial date boundary')
        attach_observations(isolated, observed)
        payload = build_input(isolated, day, instant.isoformat(), source, direct_presentation=True, article=article)
        if payload['export_status'] != 'ready':
            return dict(state, reason='No events qualified from current registration evidence')
        return dict(state, status='qualified', input=payload, registration_checks=read(isolated / CHECKS_PATH))


def assemble(prepared, draft, instant):
    payload = verify_input(prepared, instant)
    if prepared['status'] != 'qualified' or payload['source_commit'] != prepared['source_commit']:
        raise ValueError('Source or qualification state mismatch')
    article = payload['format_version'] == 4
    if article:
        fields = article_fields(payload, draft)
    else:
        errors = check_submission(payload, draft, payload)
        if errors:
            raise ValueError('; '.join(errors))
        fields = dict(full_caption=draft['full_caption'], compact_caption=draft['compact_caption'])
    package = dict(format_version=2 if article else 1, status='ready', editorial_author='chatgpt_primary',
                   publication_status='awaiting_final_human_review', generated_at=instant.isoformat(),
                   editorial_date=prepared['editorial_date'], roundup_identifier=prepared['roundup_identifier'],
                   source_commit=prepared['source_commit'], intake=prepared['intake'], input=payload,
                   **fields)
    return dict(package, package_id=fingerprint(package))


def inspect_package(package, instant):
    day = instant.astimezone(CENTRAL).date()
    if package['format_version'] not in {1, 2} or package['status'] != 'ready' or package['editorial_author'] != 'chatgpt_primary':
        raise ValueError('Package is not a ready ChatGPT draft')
    generated = dt(package['generated_at'])
    if (day.weekday() != 2 or package['editorial_date'] != day.isoformat() or generated.astimezone(CENTRAL).date() != day
            or generated > instant or package['roundup_identifier'] != target(day)):
        raise ValueError('Stale package or incorrect roundup')
    if fingerprint({k: v for k, v in package.items() if k != 'package_id'}) != package['package_id']:
        raise ValueError('Package identity checksum mismatch')
    payload = package['input']
    if fingerprint({k: v for k, v in payload.items() if k != 'editorial_input_sha256'}) != payload['editorial_input_sha256']:
        raise ValueError('Editorial input identity checksum mismatch')
    if (package['publication_status'] != 'awaiting_final_human_review' or not SHA.fullmatch(package['source_commit'])
            or payload['source_commit'] != package['source_commit']
            or payload['roundup_identifier'] != package['roundup_identifier']
            or payload['as_of'] != package['editorial_date'] or payload['export_status'] != 'ready'
            or not payload['events'] or set(package['intake']) != set(AGENTS)
            or any(value['issues'] for value in package['intake'].values())):
        raise ValueError('Incomplete package, source mismatch or incorrect publication state')
    if payload['format_version'] not in ({4} if package['format_version'] == 2 else {2, 3}):
        raise ValueError('Unsupported editorial input contract')
    if len(payload['events']) != payload['constraints']['required_event_count']:
        raise ValueError('Incorrect selected event count')
    if package['format_version'] == 2:
        if not timedelta(0) <= generated - dt(payload['qualified_at']) <= INPUT_TIMEOUT:
            raise ValueError('Article qualification was stale at generation')
        verify_article(payload, package)
        return package
    for name in ('full_caption', 'compact_caption'):
        text = package[name]
        if payload['format_version'] == 3:
            problems = check_caption(text, payload, name.removesuffix('_caption'))
            if problems:
                raise ValueError(f'Invalid {name}: ' + '; '.join(problems))
        count = payload['constraints']['character_limit']
        if (not text.strip() or len(text) > count or payload['required_heading'] not in text
                or any(event['registration_url'] not in text for event in payload['events'])):
            raise ValueError(f'Incomplete {name}')
    return package


def ref_for(day):
    return f'heads/editorial-handoff/{day.isoformat()}'


def read_ref(branch_ref):
    ref = api('git/ref/' + branch_ref, missing=True)
    if ref is None:
        return None
    commit = json.loads(ref)['object']['sha']
    details = json.loads(api(f'commits/{commit}'))
    if [(f['filename'], f['status']) for f in details['files']] != [(PACKAGE, 'added')]:
        raise ValueError('Handoff commit must add only the package file')
    blob = json.loads(api(f'contents/{PACKAGE}?ref={commit}'))
    package = json.loads(base64.b64decode(blob['content']))
    if not SHA.fullmatch(package['source_commit']) or [p['sha'] for p in details['parents']] != [package['source_commit']]:
        raise ValueError('Handoff commit does not match the declared source')
    comparison = api(f'compare/{package["source_commit"]}...main', '--jq', '.status').strip()
    if comparison not in {'ahead', 'identical'}:
        raise ValueError('Declared source is outside protected main history')
    return package, commit


def retrieve(instant, branch_ref=None):
    day = instant.astimezone(CENTRAL).date()
    entry = read_ref(branch_ref or ref_for(day))
    if entry is None:
        diagnostic = read_ref(f'heads/editorial-handoff-status/{day.isoformat()}') if branch_ref is None else None
        if diagnostic:
            packet, commit = diagnostic
            if (packet['status'] not in {'incomplete', 'failed'} or packet['editorial_date'] != day.isoformat()
                    or packet['roundup_identifier'] != target(day) or not packet['reason']
                    or fingerprint({k: v for k, v in packet.items() if k != 'package_id'}) != packet['package_id']):
                raise ValueError('Invalid editorial diagnostic package')
            return dict(packet, handoff_commit=commit)
        raise ValueError(f'Missing ready package for {day}; check the Cloud editorial task result for intake or writing blockers')
    package, commit = entry
    return dict(inspect_package(package, instant), handoff_commit=commit)


def store_ref(root, package, source, branch_ref):
    """Atomically push a data-only commit without altering the checkout or main."""
    with TemporaryDirectory() as scratch:
        index_env = dict(os.environ, GIT_INDEX_FILE=str(Path(scratch) / 'index'))
        git(root, 'read-tree', source, env=index_env)
        blob = git(root, 'hash-object', '-w', '--stdin', data=json.dumps(package, ensure_ascii=False) + '\n')
        git(root, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{PACKAGE}', env=index_env)
        tree = git(root, 'write-tree', env=index_env)
        commit = git(root, 'commit-tree', tree, '-p', source, '-m', 'Store verified editorial handoff')
        git(root, 'push', 'origin', f'{commit}:refs/{branch_ref}')

def publish(root, package, instant):
    inspect_package(package, instant)
    source = package['source_commit']
    if git(root, 'rev-parse', 'HEAD') != source or git(root, 'rev-parse', 'origin/main') != source:
        raise ValueError('Publish requires the pinned current main snapshot; fetch again before publishing')
    branch_ref = ref_for(instant.astimezone(CENTRAL).date())
    existing = api('git/ref/' + branch_ref, missing=True)
    if existing:
        current = retrieve(instant)
        if current['package_id'] != package['package_id']:
            raise ValueError('A different ready package already occupies the dated ref')
        return current
    remote_main = api('git/ref/heads/main', '--jq', '.object.sha').strip()
    if remote_main != source:
        raise ValueError('Protected main advanced during preparation; fetch and prepare current data again')
    store_ref(root, package, source, branch_ref)
    result = retrieve(datetime.now(timezone.utc))
    if result['package_id'] != package['package_id']:
        raise ValueError('Remote handoff did not match the published package')
    return result


def report_blocker(root, instant, prepared, reason, *, execution_id=None, stage=None, started_at=None, reason_code=None):
    day = instant.astimezone(CENTRAL).date()
    if day.weekday() != 2 or (prepared is not None and prepared['editorial_date'] != day.isoformat()):
        raise ValueError('Diagnostic requires the current Chicago Wednesday')
    source = git(root, 'rev-parse', 'HEAD')
    if api('git/ref/heads/main', '--jq', '.object.sha').strip() != source:
        raise ValueError('Diagnostic requires the current protected main snapshot')
    status = 'incomplete' if prepared and prepared['status'] == 'incomplete' else 'failed'
    message = (prepared['reason'] if status == 'incomplete' else reason)
    if not message:
        raise ValueError('A diagnostic reason is required')
    packet = dict(format_version=1, status=status, editorial_author='chatgpt_primary',
                  editorial_date=day.isoformat(), generated_at=instant.isoformat(), roundup_identifier=target(day),
                  source_commit=source, intake=prepared['intake'] if prepared else {}, reason=message)
    if started_at and (dt(started_at) > instant or dt(started_at).astimezone(CENTRAL).date() != day):
        raise ValueError('Diagnostic startup timestamp must precede reporting on the editorial day')
    if any((execution_id, stage, started_at, reason_code)):
        diagnostic = dict(execution_id=execution_id, last_completed_stage=stage)
        if started_at:
            diagnostic['started_at'] = started_at
        if reason_code:
            diagnostic['reason_code'] = reason_code
        packet['application_diagnostic'] = diagnostic
    packet['package_id'] = fingerprint(packet)
    branch = f'heads/editorial-handoff-status/{day.isoformat()}'
    if read_ref(branch) is None:
        store_ref(root, packet, source, branch)
    return retrieve(instant)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('preflight', 'prepare', 'assemble', 'publish', 'retrieve', 'report'))
    parser.add_argument('--prepared', type=Path)
    parser.add_argument('--draft', type=Path)
    parser.add_argument('--package', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--reason')
    parser.add_argument('--execution-id', type=UUID)
    parser.add_argument('--started-at', help='Actual RFC3339 application start after runtime initialization')
    parser.add_argument('--reason-code', choices=('repository_unavailable', 'intake_incomplete', 'qualification_failed',
                                                 'assembly_failed', 'publish_failed', 'missing_handoff', 'retrieval_failed'))
    parser.add_argument('--last-completed-stage', choices=('checkout', 'intake_preflight', 'qualification', 'assembly', 'handoff_publication', 'retrieval'))
    parser.add_argument('--article-copy-dir', type=Path, help='New directory for a verified article copy')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    try:
        if any((args.execution_id, args.last_completed_stage, args.started_at, args.reason_code)) and args.mode != 'report':
            raise ValueError('Diagnostic options require report mode')
        if args.article_copy_dir and args.mode != 'retrieve':
            raise ValueError('--article-copy-dir requires retrieve')
        if args.mode == 'preflight':
            day = now.astimezone(CENTRAL).date()
            if day.weekday() == 1:
                day += timedelta(days=1)
            result = intake_state(ROOT, day, open_intake_prs())
        elif args.mode == 'prepare':
            result = prepare(ROOT, now, open_intake_prs(), article=True)
        elif args.mode == 'assemble':
            result = assemble(read(args.prepared), read(args.draft), now)
        elif args.mode == 'publish':
            result = publish(ROOT, read(args.package), now)
        elif args.mode == 'report':
            result = report_blocker(ROOT, now, read(args.prepared) if args.prepared else None, args.reason,
                                    execution_id=str(args.execution_id) if args.execution_id else None,
                                    stage=args.last_completed_stage, started_at=args.started_at, reason_code=args.reason_code)
        else:
            result = retrieve(now)
            if args.article_copy_dir and result['status'] == 'ready' and result['format_version'] == 2:
                from jarvis_article import write_article_copy
                write_article_copy(result, args.article_copy_dir)
        if args.output:
            write(args.output, result)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result.get('status') in {'incomplete', 'failed'})
    except (ValueError, OSError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({'status': 'failed', 'reason': str(exc)}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
