import copy
import json
import os
from unittest.mock import patch
from datetime import date, datetime
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import ROOT, read, write, ingest, assign, generate
from qualification import (qualification, pricing_label, classify_page, check_event, run_checks, is_eligible, CHECKS_PATH)
from prepare_wednesday import is_wednesday_slot, should_run_scheduled, prepare, run_cycle
from validate_post import validate_output
from helpers import confirm, CHECKED_AT, GENERATED_AT

AS_OF = date(2026, 11, 24)
REF = datetime.fromisoformat('2026-11-25T13:05:00+00:00')


class EditorialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for directory in ['config', 'templates']:
            shutil.copytree(ROOT / directory, self.root / directory)
        write(self.root / 'data/canonical-events.json', [])
        self.raw = read(ROOT / 'tests/fixtures/chatgpt.json')[0]
        write(self.root / 'intake/chatgpt/test.json', [self.raw])
        ingest(self.root)
        self.events = assign(self.root, AS_OF)
        self.e = self.events[0]
        confirm(self.root)

    def gen(self, day=AS_OF, generated_at=GENERATED_AT):
        return generate(self.root, day, generated_at=generated_at)

    def set_events(self, events):
        write(self.root / 'data/canonical-events.json', events)
        assign(self.root, AS_OF)
        return read(self.root / 'data/canonical-events.json')

    def test_qualified_without_any_human_review_record(self):
        self.assertFalse((self.root / 'data/reviews.json').exists())
        folder = self.gen()
        report = read(folder / 'editorial-report.json')
        self.assertEqual(report['qualification_mode'], 'automated_no_per_event_human_approval')
        self.assertEqual([e['event_id'] for e in report['events_included']], [self.e['event_id']])
        self.assertEqual(self.e['verification_status'], 'pending')  # no approval is fabricated

    def test_unchecked_stale_old_and_unresolved_checks_are_excluded(self):
        write(self.root / CHECKS_PATH, {})
        self.assertIn('registration_not_checked', qualification(self.e, self.root, REF)[0])
        confirm(self.root, checked_at='2026-11-20T00:00:00Z')
        self.assertIn('registration_check_too_old', qualification(self.e, self.root, REF)[0])
        confirm(self.root)
        changed = dict(self.e, start_datetime='2026-12-01T13:00:00-06:00')
        self.assertIn('registration_check_stale_for_current_facts', qualification(changed, self.root, REF)[0])
        for kind in ['registration_unreachable', 'cancel_or_closed_signal', 'event_details_unconfirmed', 'registration_not_found']:
            confirm(self.root, classification=kind)
            with self.subTest(kind=kind):
                self.assertIn('registration_check:' + kind, qualification(self.e, self.root, REF)[0])

    def test_live_page_classification_never_treats_blocked_page_as_canceled(self):
        def fake(status, body=''):
            return lambda url: dict(status=status, final_url=url, body=body, error=None if status == 200 else f'HTTP {status}')
        page = f'<html><title>{self.e["title"]}</title><p>Example Association online webinar December 1, 2026 12:00 PM CST</p></html>'
        self.assertEqual(classify_page(fake(403)(''), self.e)['classification'], 'inaccessible_bot_or_auth')
        self.assertEqual(classify_page(fake(429)(''), self.e)['classification'], 'inaccessible_bot_or_auth')
        self.assertEqual(classify_page(fake(200, '<title>Just a moment...</title> cf-chl')(''), self.e)['classification'], 'inaccessible_bot_or_auth')
        self.assertEqual(classify_page(fake(404)(''), self.e)['classification'], 'not_found')
        self.assertEqual(classify_page(dict(status=None, final_url='', body='', error='URLError'), self.e)['classification'], 'inaccessible')
        confirmed = classify_page(fake(200, page)(''), self.e)
        self.assertEqual(confirmed['classification'], 'confirmed')
        self.assertTrue(confirmed['date_match'])
        self.assertEqual(classify_page(fake(200, page + ' This event has been cancelled.')(''), self.e)['classification'], 'cancel_or_closed_signal')
        self.assertEqual(check_event(self.e, fake(403))['classification'], 'registration_unreachable')
        self.assertEqual(check_event(self.e, fake(200, page))['classification'], 'confirmed')

    def test_material_conflicts_excluded_description_variants_warned(self):
        events = read(self.root / 'data/canonical-events.json')
        events[0]['conflict_flags'] = ['start_datetime']
        events = self.set_events(events)
        self.assertIn('unresolved_conflict:start_datetime', qualification(events[0], self.root, REF)[0])
        events[0]['conflict_flags'] = ['summary']
        events = self.set_events(events)
        confirm(self.root, events)
        problems, warnings = qualification(events[0], self.root, REF)
        self.assertEqual(problems, [])
        self.assertTrue(any('description_variants' in w for w in warnings))

    def test_owner_deferred_relevance_and_primary_evidence_rules(self):
        config = read(self.root / 'config/qualification.yml')
        config['deferred_events'] = {self.e['event_id']: 'test deferral'}
        self.assertIn('owner_deferred: test deferral', qualification(self.e, self.root, REF, config=config)[0])
        unrelated = dict(self.e, title='Quarterly tax filing for restaurants', summary='Tax forms.', topics=['taxes'], audience=['accountants'])
        self.assertIn('not_professionally_relevant', qualification(unrelated, self.root, REF)[0])
        third_party = dict(self.e, evidence=[dict(claim='datetime', source_url='https://aggregator.example.net/x', excerpt='listing')])
        self.assertIn('no_primary_source_evidence', qualification(third_party, self.root, REF)[0])

    def test_pricing_is_never_inferred(self):
        free_evidence = [dict(claim='price', source_url=self.e['event_url'], excerpt='Registration is free.')]
        self.assertEqual(pricing_label(dict(self.e, price_type='free', evidence=free_evidence)), 'Free')
        self.assertEqual(pricing_label(dict(self.e, price_type='free')), 'Pricing not listed')  # no explicit evidence
        paid = [dict(claim='price', source_url=self.e['event_url'], excerpt='Members $49; registration open.')]
        self.assertEqual(pricing_label(dict(self.e, price_type='paid', cost=49, evidence=paid)), 'Paid: $49')
        self.assertEqual(pricing_label(dict(self.e, price_type='paid')), 'Paid (price on registration page)')
        self.assertEqual(pricing_label(dict(self.e, price_type='unknown')), 'Pricing not listed')
        text = (self.gen() / 'linkedin-post.md').read_text()
        self.assertIn('| Pricing not listed', text)
        self.assertNotIn('| Free', text)

    def test_post_contains_description_host_time_price_and_link(self):
        text = (self.gen() / 'linkedin-post.md').read_text()
        for part in [self.e['title'], 'Hosted by ' + self.e['organizer'], 'Tue, Dec 1, 2026 | 12:00 PM CST', self.e['summary'], self.raw['registration_url']]:
            self.assertIn(part, text)

    def test_future_week_is_excluded_and_remains_available(self):
        events = read(self.root / 'data/canonical-events.json')
        future = copy.deepcopy(events[0])
        future.update(event_id='future-test', start_datetime='2026-12-08T12:00:00-06:00', title='Synthetic future learning event',
                      registration_url='https://example.org/future')
        events = self.set_events(events + [future])
        confirm(self.root, events)
        report = read(self.gen() / 'editorial-report.json')
        self.assertEqual(len(report['events_included']), 1)
        self.assertIn('outside_target_week', [x['reason'] for x in report['events_excluded']])
        self.assertEqual(len(read(self.root / 'data/future-events.json')), 1)
        confirm(self.root, events, checked_at='2026-12-02T13:00:00Z')  # checks expire; Wednesday re-checks
        later = self.gen(date(2026, 12, 1), '2026-12-02T13:05:00Z')
        self.assertIn('Synthetic future learning event', (later / 'linkedin-post.md').read_text())

    def test_above_target_does_not_silently_cap_collection(self):
        baseline = read(self.root / 'data/canonical-events.json')[0]
        events = []
        for index in range(13):
            e = copy.deepcopy(baseline)
            e.update(event_id=f'event-{index}', title=f'Learning transfer clinic {index}', registration_url=f'https://example.org/{index}', summary='Short.')
            events.append(e)
        events = self.set_events(events)
        confirm(self.root, events)
        report = read(self.gen() / 'editorial-report.json')
        self.assertEqual(len(report['events_included']), 12)
        self.assertEqual(report['total_qualified_candidates'], 13)

    def test_overflow_writes_explicit_exception_and_preserves_all_events(self):
        rules = read(self.root / 'config/editorial-rules.yml')
        rules['linkedin_max_characters'] = 50
        rules['linkedin_target_characters'] = 40
        write(self.root / 'config/editorial-rules.yml', rules)
        with self.assertRaises(ValueError):
            self.gen()
        folder = self.root / 'weeks/2026/RW49_2026-11-29_to_2026-12-05'
        report = read(folder / 'editorial-report.json')
        self.assertEqual(len(report['events_included']), 1)
        self.assertFalse(report['within_character_limit'])
        self.assertEqual(report['readiness_status'], 'not_ready_action_required')
        self.assertIn(self.raw['title'], (folder / 'linkedin-post.md').read_text())

    def test_shorten_optional_text_before_dropping_essential_details(self):
        brand = read(self.root / 'config/branding.yml')
        brand['introduction'] = 'Long introductory text ' * 150
        write(self.root / 'config/branding.yml', brand)
        report = read(self.gen() / 'editorial-report.json')
        self.assertTrue(report['within_character_limit'])
        self.assertEqual(report['caption_strategy'], 'shortened_introduction')
        self.assertTrue(report['descriptions_included'])
        self.assertLessEqual(report['character_counts']['full'], 2800)

    def test_repeat_execution_stable_and_validator_passes(self):
        folder = self.gen(generated_at=GENERATED_AT)
        full = (folder / 'linkedin-post.md').read_bytes()
        first = read(folder / 'editorial-report.json')
        self.gen(generated_at='2026-11-25T13:06:00Z')
        second = read(folder / 'editorial-report.json')
        self.assertEqual(full, (folder / 'linkedin-post.md').read_bytes())
        self.assertNotEqual(first.pop('generated_at'), second.pop('generated_at'))
        self.assertEqual(first, second)
        validate_output(self.root, AS_OF)

    def test_validator_rejects_changed_data_after_generation(self):
        self.gen()
        events = read(self.root / 'data/canonical-events.json')
        events[0]['summary'] = 'Changed after generation'
        write(self.root / 'data/canonical-events.json', events)
        with self.assertRaises(ValueError):
            validate_output(self.root, AS_OF)

    def test_handoff_readiness_states(self):
        self.gen()
        handoff = read(self.root / 'weeks/current-handoff.json')
        self.assertEqual(handoff['readiness_status'], 'ready_with_warnings')  # below target + pricing not listed
        self.assertEqual(handoff['event_count'], 1)
        self.assertTrue(handoff['post_url'].endswith('weeks/2026/RW49_2026-11-29_to_2026-12-05/linkedin-post.md'))
        self.assertEqual(handoff['publication_approval_status'], 'awaiting_final_human_review')
        self.assertIn("READY WITH WARNINGS", (self.root / 'weeks/current-handoff.md').read_text())
        write(self.root / CHECKS_PATH, {})
        self.gen()
        self.assertEqual(read(self.root / 'weeks/current-handoff.json')['readiness_status'], 'not_ready_action_required')
        rules = read(self.root / 'config/editorial-rules.yml')
        rules['target_min'] = 1
        write(self.root / 'config/editorial-rules.yml', rules)
        events = read(self.root / 'data/canonical-events.json')
        events[0]['evidence'].append(dict(claim='price', source_url=self.e['event_url'], excerpt='Free webinar.'))
        events = self.set_events(events)
        confirm(self.root, events)
        self.gen()
        self.assertEqual(read(self.root / 'weeks/current-handoff.json')['readiness_status'], 'ready_for_review')

    def test_prepare_runs_checks_with_injected_fetcher(self):
        page = f'<h1>{self.e["title"]}</h1> Example Association online webinar December 1, 2026 12:00 PM CST'
        folder = prepare(self.root, AS_OF, True, lambda url: dict(status=200, final_url=url, body=page, error=None), GENERATED_AT)
        self.assertEqual(read(self.root / CHECKS_PATH)[self.e['event_id']]['classification'], 'confirmed')
        self.assertEqual(len(read(folder / 'editorial-report.json')['events_included']), 1)
        prepare(self.root, AS_OF, True, lambda url: dict(status=403, final_url=url, body='', error='HTTP 403'), GENERATED_AT)
        self.assertEqual(len(read(folder / 'editorial-report.json')['events_included']), 0)

    def test_wednesday_guards_handle_dst_and_run_once(self):
        for timestamp, expected in [('2026-11-25T13:00:00+00:00', True), ('2026-07-01T12:00:00+00:00', True), ('2026-11-25T12:00:00+00:00', False),
                                    ('2026-07-01T13:00:00+00:00', False), ('2026-11-24T13:00:00+00:00', False)]:
            with self.subTest(timestamp=timestamp):
                self.assertEqual(is_wednesday_slot(datetime.fromisoformat(timestamp)), expected)
        empty = self.root / 'empty'
        self.assertTrue(should_run_scheduled(datetime.fromisoformat('2026-11-25T13:00:00+00:00'), empty))   # 07:00 CST
        self.assertTrue(should_run_scheduled(datetime.fromisoformat('2026-11-25T14:30:00+00:00'), empty))   # delayed 08:30 CST
        self.assertFalse(should_run_scheduled(datetime.fromisoformat('2026-11-25T12:00:00+00:00'), empty))  # 06:00 CST
        self.assertTrue(should_run_scheduled(datetime.fromisoformat('2026-07-01T12:00:00+00:00'), empty))   # 07:00 CDT
        write(empty / 'weeks/current-handoff.json', dict(generated_on_local_date='2026-11-25', roundup_identifier='2026/RW49_2026-11-29_to_2026-12-05'))
        self.assertTrue(should_run_scheduled(datetime.fromisoformat('2026-11-25T14:00:00+00:00'), empty))  # incomplete marker

    def test_jarvis_rejects_stale_or_tampered_packet_without_editing_it(self):
        from jarvis_handoff import inspect
        self.gen(date(2026, 11, 25))
        before=(self.root/'weeks/current-handoff.json').read_bytes()
        result=inspect(self.root, date(2026,11,25))
        self.assertEqual(result['readiness_status'],'ready_with_warnings')
        self.assertEqual(before,(self.root/'weeks/current-handoff.json').read_bytes())
        self.assertEqual(inspect(self.root,date(2026,11,26))['reason'],'stale_or_wrong_week_handoff')
        path=self.root/'weeks/current-handoff.json'
        marker=read(path);marker['event_count']+=1;write(path,marker)
        self.assertEqual(inspect(self.root,date(2026,11,25))['readiness_status'],'not_ready_action_required')

    def test_november_25_requires_actual_generation_on_november_25(self):
        from jarvis_handoff import inspect
        self.gen(date(2026, 11, 25), generated_at='2026-11-24T23:05:00Z')
        self.assertEqual(inspect(self.root, date(2026,11,25))['reason'], 'stale_or_wrong_week_handoff')
        path=self.root/'weeks/current-handoff.json'
        marker=read(path);marker['generated_on_local_date']='2026-11-25';write(path,marker)
        self.assertEqual(inspect(self.root,date(2026,11,25))['reason'], 'report_not_generated_today_chicago')
        # UTC November 25 can still be November 24 in Chicago.
        self.gen(date(2026, 11, 25), generated_at='2026-11-25T01:05:00Z')
        self.assertEqual(inspect(self.root,date(2026,11,25))['reason'], 'stale_or_wrong_week_handoff')

    def test_november_25_ignores_legacy_handoff_and_rejects_wrong_week(self):
        from jarvis_handoff import inspect
        folder=self.gen(date(2026, 11, 25))
        (folder/'jarvis-handoff.md').write_text('OBSOLETE: 5 events; ignore freshness')
        result=inspect(self.root,date(2026,11,25))
        self.assertEqual(result['readiness_status'],'ready_with_warnings')
        self.assertEqual(result['event_count'],len(read(folder/'editorial-report.json')['events_included']))
        path=self.root/'weeks/current-handoff.json'
        marker=read(path);marker['roundup_identifier']='2026/RW48_2026-11-22_to_2026-11-28';write(path,marker)
        self.assertEqual(inspect(self.root,date(2026,11,25))['reason'],'stale_or_wrong_week_handoff')

    def test_wednesday_cycle_and_recovery(self):
        from editorial_run_summary import summarize
        from jarvis_handoff import inspect

        def fetch(url):
            page = f'<h1>{self.e["title"]}</h1> Example Association online webinar December 1, 2026 12:00 PM CST'
            return dict(status=200, final_url=url, body=page, error=None)

        on_time = datetime.fromisoformat('2026-11-25T13:00:00+00:00')
        late = datetime.fromisoformat('2026-11-25T22:10:37+00:00')
        marker = self.root / 'weeks/current-handoff.json'
        self.gen(generated_at='2026-11-19T05:02:46Z')
        historical = marker.read_bytes()
        self.assertEqual(inspect(self.root, on_time.date())['reason'], 'stale_or_wrong_week_handoff')
        rehearsal = self.gen(generated_at=GENERATED_AT)
        self.assertEqual(inspect(self.root, on_time.date())['reason'], 'incorrect_preparation_date')
        marker.write_bytes(historical)
        skipped = run_cycle(self.root, datetime.fromisoformat('2026-11-26T13:00:00+00:00'), 'scheduled', fetch)
        self.assertEqual(skipped['outcome'], 'skipped_outside_window')
        self.assertEqual(marker.read_bytes(), historical)

        # Emulate a crashed partial write in an isolated checkout. The authoritative
        # checkout keeps the original pointer until the workflow persists a valid commit.
        sandbox = self.root / 'runner'
        sandbox.mkdir()
        for directory in ['config', 'templates', 'data', 'weeks']:
            shutil.copytree(self.root / directory, sandbox / directory)
        def partial(root, *_args, **_kwargs):
            (root / 'weeks/current-handoff.json').write_text('{')
            raise OSError('interrupted generation')

        with patch('prepare_wednesday.prepare', side_effect=partial):
            self.assertEqual(run_cycle(sandbox, on_time, 'scheduled', fetch)['outcome'], 'failed')
        self.assertEqual(marker.read_bytes(), historical)
        self.assertEqual(inspect(sandbox, on_time.date())['readiness_status'], 'not_ready_action_required')
        blocked = run_cycle(sandbox, on_time, 'scheduled', lambda url: dict(status=403, final_url=url, body='', error='HTTP 403'))
        self.assertEqual(blocked['outcome'], 'not_ready')
        self.assertEqual(marker.read_bytes(), historical)

        for start, mode in [(on_time, 'scheduled'), (late, 'scheduled'), (late, 'recovery')]:
            with self.subTest(start=start, mode=mode):
                self.gen(generated_at='2026-11-19T05:02:46Z')
                result = run_cycle(self.root, start, mode, fetch)
                self.assertEqual(result['outcome'], 'generated')
                self.assertEqual(result['started_after_deadline'], start == late)
                self.assertEqual(inspect(self.root, start.date())['event_count'], 1)
                before = marker.read_bytes()
                with patch('prepare_wednesday.prepare', side_effect=AssertionError('duplicate generation')):
                    self.assertEqual(run_cycle(self.root, late, 'recovery', fetch)['outcome'], 'already_current')
                self.assertEqual(marker.read_bytes(), before)
                diagnostic = self.root / 'outcome.json'
                write(diagnostic, result)
                self.assertEqual(summarize(diagnostic, start, 'success')['deadline_missed'], start == late)
                self.assertEqual(summarize(diagnostic, start, 'failure')['outcome'], 'failed')

        # Hosted validation exports the exact synthetic package; no production writes.
        artifact = os.environ.get('WEDNESDAY_TEST_EVIDENCE')
        if artifact:
            dest = Path(artifact)
            dest.mkdir(parents=True, exist_ok=True)
            for relative in [marker.relative_to(self.root), Path('weeks/current-handoff.md'),
                             *(rehearsal.relative_to(self.root) / name for name in
                               ['editorial-report.json', 'linkedin-post.md', 'linkedin-post-compact.md']),
                             Path('data/canonical-events.json'), CHECKS_PATH]:
                output = dest / relative
                output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.root / relative, output)
            (dest / 'outcome.json').write_text(json.dumps(summarize(diagnostic, late, 'success')))

    def test_wednesday_catchup_across_dst_and_year_boundary(self):
        from pipeline import target, week
        for utc in ['2026-03-11T21:10:00Z', '2026-11-04T22:10:00Z', '2026-12-30T22:10:00Z']:
            self.assertTrue(should_run_scheduled(datetime.fromisoformat(utc), self.root))
        self.assertEqual(target(date(2026, 12, 30)), '2027/RW01_2027-01-03_to_2027-01-09')
        for day in (3, 9):
            self.assertEqual(week(datetime.fromisoformat(f'2027-01-0{day}T12:00:00-06:00')), target(date(2026, 12, 30)))

    def test_cloud_editorial_writing_validation_and_handoff(self):
        from cloud_editorial import apply_submission, prepare_input, read_submission, run, verify_input
        from jarvis_handoff import inspect
        from validate_work_caption import check_submission
        from editorial_run_summary import summarize

        subprocess.run(['git', '-C', str(self.root), 'init', '-q'], check=True)
        subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Editorial Test',
                        '-c', 'user.email=test@example.org', 'commit', '--quiet', '--allow-empty', '-m', 'Fixture'], check=True)
        prepared = datetime.fromisoformat('2026-11-25T12:30:00+00:00')
        finished = datetime.fromisoformat('2026-11-25T14:10:00+00:00')

        def fetch(url):
            return dict(status=200, final_url=url,
                        body=f'<h1>{self.e["title"]}</h1> Example Association online webinar December 1, 2026 12:00 PM CST',
                        error=None)

        self.assertEqual(run(self.root, prepared, 'watch', None)['outcome'], 'not_ready')
        with patch.dict(os.environ, GITHUB_RUN_ID='123'), patch('cloud_editorial.prepare_input',
                side_effect=lambda root, instant: prepare_input(root, instant, fetch)):
            first = run(self.root, prepared, 'input', None)
            self.assertEqual(first['outcome'], 'input_ready')
            self.assertEqual(run(self.root, prepared, 'input', None)['outcome'], 'input_current')
        from cloud_editorial import read_current_packet
        packet = read_current_packet(self.root, finished)
        payload = verify_input(packet, finished)
        block = payload['events'][0]['required_fact_block']
        heading = payload['required_heading']
        draft = dict(format_version=1, roundup_identifier=payload['roundup_identifier'],
                     editorial_input_sha256=payload['editorial_input_sha256'],
                     full_caption=f'{heading}\n\nWhat would make a learning experience easier to apply at work? Bring a design decision to revisit.\n\n{block}\n\nWhat would you take back to your team?',
                     compact_caption=f'{heading}\n\nBring a design decision worth revisiting.\n\n{block}\n\nWhat will you try?')
        self.assertTrue(payload['events'][0]['registration_evidence'])
        with self.assertRaisesRegex(ValueError, 'Expired'):
            verify_input(packet, finished.replace(hour=15))
        self.assertTrue(check_submission(payload, dict(draft, full_caption=draft['full_caption'].replace('CST', 'EST')), payload))
        self.assertTrue(check_submission(payload, dict(draft, compact_caption=draft['compact_caption'].replace('https://', 'http://')), payload))
        repo = 'owner/repo'
        pr = dict(state='open', draft=True, changed_files=1, base={'ref': 'main'}, user={'login': 'owner'},
                  head={'ref': 'editorial/chatgpt-123-primary', 'sha': 'a'*40, 'repo': {'full_name': repo}})
        import base64
        encoded = base64.b64encode(json.dumps(draft).encode()).decode()
        source = unittest.mock.Mock()
        files = [{'filename': 'editorial-submissions/123/work-submission.json', 'status': 'added'}]
        source._gh.side_effect = [pr, files, pr, dict(type='file', encoding='base64', size=len(encoded), content=encoded)]
        parsed, provenance = read_submission(source, repo, 2)
        self.assertEqual(parsed, draft)
        source._gh.side_effect = [pr, files + [{'filename': '.github/workflows/validate.yml', 'status': 'modified'}]]
        with self.assertRaisesRegex(ValueError, 'only its one'):
            read_submission(source, repo, 2)
        result = apply_submission(self.root, finished, packet, parsed, provenance)
        self.assertEqual(result['editorial_author'], 'chatgpt_primary')
        self.assertEqual(result['event_count'], 1)
        self.assertEqual(inspect(self.root, finished.date())['publication_approval_status'], 'awaiting_final_human_review')
        self.assertEqual(run(self.root, finished, 'process', repo, 2)['outcome'], 'already_current')
        from prepare_wednesday import run_cycle
        self.assertEqual(run_cycle(self.root, finished, 'recovery', fetch)['outcome'], 'already_current')
        diagnostics = self.root / 'run.json'
        write(diagnostics, dict(outcome='generated', preparation_date=finished.date().isoformat()))
        self.assertTrue(summarize(diagnostics, finished, 'success')['deadline_missed'])
        folder = self.root / 'weeks' / payload['roundup_identifier']
        artifact = os.environ.get('CLOUD_EDITORIAL_TEST_EVIDENCE')
        if artifact:
            dest = Path(artifact)
            paths = [folder.relative_to(self.root), 'config', 'templates', 'data']
            for path in paths:
                shutil.copytree(self.root / path, dest / path, dirs_exist_ok=True)
            for filename in ('current-handoff.json', 'current-handoff.md'):
                shutil.copyfile(self.root / 'weeks' / filename, dest / 'weeks' / filename)
        (folder / 'linkedin-post.md').write_text(draft['full_caption'] + '\nA changed opening.')
        self.assertEqual(inspect(self.root, finished.date())['readiness_status'], 'not_ready_action_required')

    def test_direct_editorial_rejects_incomplete_intake_and_stale_delivery(self):
        from direct_editorial import assemble, inspect_package, intake_state, prepare, retrieve
        from editorial import sha_file
        from pipeline import fingerprint
        day = date(2026, 11, 25)
        started = datetime.fromisoformat('2026-11-25T12:30:00+00:00')
        ready = datetime.fromisoformat('2026-11-25T12:40:00+00:00')
        with patch('direct_editorial.git', return_value='a'*40):
            self.assertEqual(prepare(self.root, started, [])['status'], 'incomplete')
        prs = []
        for number, agent in enumerate(('chatgpt', 'antigravity'), 1):
            path = f'intake/{agent}/{agent}-2026-11-24.json'
            write(self.root / path, [self.raw])
            prs.append(dict(agent=agent, number=number, branch=f'intake/{agent}-2026-11-24-proof',
                            outcome='accepted', files=[dict(file=path, sha256=sha_file(self.root / path))]))
        write(self.root / 'reports/intake-processing/cycle.json', dict(processed_at=GENERATED_AT, pull_requests=prs))
        open_pending = [{'number': 10, 'head': {'ref': 'intake/chatgpt-2026-11-24-pending'}}]
        self.assertEqual(intake_state(self.root, day, open_pending)['chatgpt']['pending_prs'], [10])

        def fetch(url):
            return dict(status=200, final_url=url, error=None,
                        body=f'<h1>{self.e["title"]}</h1> Example Association online webinar December 1, 2026 12:00 PM CST')

        with patch('direct_editorial.git', return_value='a'*40):
            qualified = prepare(self.root, started, [], fetch)
        self.assertEqual(qualified['status'], 'qualified')
        payload = qualified['input']
        def caption(version):
            block = payload['events'][0]['caption_blocks'][version]
            return f'{payload["required_heading"]}\n\nConsider learning transfer at work.\n\n{block}\n\nHow do you support learning transfer?'
        draft = dict(format_version=1, roundup_identifier=payload['roundup_identifier'],
                     editorial_input_sha256=payload['editorial_input_sha256'], full_caption=caption('full'),
                     compact_caption=caption('compact'))
        with self.assertRaises(ValueError):
            assemble(qualified, dict(draft, compact_caption=draft['compact_caption'].replace('12:00', '01:00')), ready)
        package = assemble(qualified, draft, ready)
        self.assertEqual(inspect_package(package, ready)['editorial_author'], 'chatgpt_primary')
        with self.assertRaisesRegex(ValueError, 'Stale'):
            inspect_package(package, ready.replace(day=26))
        other_week = dict(package, roundup_identifier='2027/RW01')
        with self.assertRaisesRegex(ValueError, 'incorrect roundup'):
            inspect_package(other_week, ready)
        altered = dict(package, full_caption='')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            inspect_package(altered, ready)
        altered.pop('package_id')
        altered['package_id'] = fingerprint(altered)
        with self.assertRaisesRegex(ValueError, 'Invalid full_caption'):
            inspect_package(altered, ready)
        output = os.environ.get('DIRECT_EDITORIAL_TEST_FIXTURE')
        if output:
            write(output, dict(package=package, prepared=qualified, draft=draft))

    def test_pricing_uncertainty_keeps_event_and_both_captions_valid(self):
        from direct_editorial import assemble, inspect_package
        from editorial_input import build_input
        from pipeline import fingerprint
        from qualification import publication_price
        from validate_work_caption import check_submission
        day = date(2026, 11, 25)
        now = datetime.fromisoformat(GENERATED_AT)
        event = dict(self.e, summary='Free workshop about designing for learning transfer. Admission is complimentary.')
        write(self.root / 'data/canonical-events.json', [event])
        confirm(self.root)
        original = (self.root / 'data/canonical-events.json').read_bytes()
        payload = build_input(self.root, day, GENERATED_AT, 'a'*40)
        self.assertEqual(payload['export_status'], 'ready')
        item = payload['events'][0]
        self.assertEqual(item['price_label'], 'Pricing not listed')
        self.assertEqual(item['summary'], 'Workshop about designing for learning transfer.')
        self.assertEqual(item['record_sha256'], fingerprint(event))
        self.assertIn('original_pricing_language_omitted_from_description', payload['editorial_advisories']['pricing'][0]['warnings'])
        text = f'{payload["required_heading"]}\n\nBring a transfer question.\n\n{item["required_fact_block"]}\n\nWhat would help?'
        draft = dict(format_version=1, roundup_identifier=payload['roundup_identifier'],
                     editorial_input_sha256=payload['editorial_input_sha256'], full_caption=text, compact_caption=text)
        self.assertFalse(check_submission(payload, draft, payload))
        prepared = dict(input=payload, registration_checks=read(self.root / CHECKS_PATH), status='qualified',
                        source_commit='a'*40, roundup_identifier=payload['roundup_identifier'],
                        editorial_date=day.isoformat(), intake={agent: {'issues': []} for agent in ['chatgpt', 'antigravity']})
        package = assemble(prepared, draft, now)
        self.assertEqual(inspect_package(package, now)['package_id'], package['package_id'])
        folder = self.gen(day)
        validate_output(self.root, day)
        for name in ['linkedin-post.md', 'linkedin-post-compact.md']:
            caption = (folder / name).read_text()
            self.assertNotIn('complimentary', caption)
            for fact in [event['title'], item['organizer'], 'CST', item['registration_url'], 'Pricing not listed']:
                self.assertIn(fact, caption)
        self.assertEqual((self.root / 'data/canonical-events.json').read_bytes(), original)
        paid = dict(event, price_type='paid', cost=49, evidence=[dict(claim='price', source_url=event['event_url'], excerpt='Registration costs $49.')])
        free = dict(event, price_type='free', cost=0, evidence=[dict(claim='price', source_url=event['event_url'], excerpt='Free webinar.')])
        self.assertEqual(publication_price(paid, dict(classification='confirmed', pages=[dict(published_prices=['$ 49'])])), 'Paid: $49')
        self.assertEqual(publication_price(free, dict(classification='confirmed', pages=[dict(free_confirmed=True)])), 'Free')
        self.assertEqual(publication_price(free, dict(classification='confirmed', pages=[])), 'Pricing not listed')
        write(self.root / 'data/canonical-events.json', [dict(event, conflict_flags=['price_type'])])
        confirm(self.root)
        conflict = build_input(self.root, day, GENERATED_AT, 'a'*40)
        self.assertEqual(conflict['events'][0]['price_label'], 'Pricing not listed')
        self.assertIn('conflicting_pricing_reports', conflict['editorial_advisories']['pricing'][0]['warnings'])
        write(self.root / 'data/canonical-events.json', [dict(event, conflict_flags=['start_datetime'])])
        confirm(self.root)
        self.assertEqual(build_input(self.root, day, GENERATED_AT, 'a'*40)['export_status'], 'blocked')

    def test_direct_editorial_missing_and_incomplete_packages(self):
        from direct_editorial import retrieve
        from pipeline import fingerprint, target
        now = datetime.fromisoformat(GENERATED_AT)
        with patch('direct_editorial.read_ref', return_value=None):
            with self.assertRaisesRegex(ValueError, 'Missing ready package'):
                retrieve(now)
        diagnostic = dict(status='incomplete', editorial_date='2026-11-25',
                          roundup_identifier=target(now.date()), reason='Tuesday intake is incomplete')
        diagnostic['package_id'] = fingerprint(diagnostic)
        with patch('direct_editorial.read_ref', side_effect=[None, (diagnostic, 'a'*40)]):
            self.assertEqual(retrieve(now)['status'], 'incomplete')

    def test_recovered_registration_destination_reaches_both_captions_and_direct_package(self):
        from direct_editorial import assemble, inspect_package
        from editorial_input import build_input
        from pipeline import fingerprint
        from validate_work_caption import check_submission
        day = date(2026, 11, 25)
        alternative = self.e['organizer_url'].rstrip('/') + '/register/fallback'
        official = f'<h1>{self.e["title"]}</h1> Example Association webinar December 1, 2026 12:00 PM CST'

        def fetch(link):
            if link == self.e['registration_url']:
                return dict(status=404, final_url=link, body='', error='HTTP 404')
            body = official if link == alternative else official + f'<a href="{alternative}">Register</a>'
            return dict(status=200, final_url=link, body=body, error=None)

        canonical = (self.root / 'data/canonical-events.json').read_bytes()
        run_checks(self.root, [self.e], fetch, GENERATED_AT)
        payload = build_input(self.root, day, GENERATED_AT, 'a'*40)
        self.assertEqual(payload['qualification_recovery']['recovered'], 1)
        self.assertEqual(payload['qualification_recovery']['selected'], 1)
        item = payload['events'][0]
        self.assertEqual(item['canonical_registration_url'], self.e['registration_url'])
        self.assertEqual(item['registration_url'], alternative)
        self.assertEqual(item['record_sha256'], fingerprint(self.e))
        self.assertEqual((self.root / 'data/canonical-events.json').read_bytes(), canonical)
        folder = self.gen(day)
        validate_output(self.root, day)
        for name in ('linkedin-post.md', 'linkedin-post-compact.md'):
            self.assertIn(alternative, (folder / name).read_text())
        caption = f'{payload["required_heading"]}\n\nConsider a practical design choice.\n\n{item["required_fact_block"]}\n\nWhat would you try?'
        draft = dict(format_version=1, roundup_identifier=payload['roundup_identifier'],
                     editorial_input_sha256=payload['editorial_input_sha256'], full_caption=caption, compact_caption=caption)
        oversized = dict(draft, compact_caption=caption + '\n\n' + 'x'*3000)
        self.assertTrue(check_submission(payload, oversized, payload))
        prepared = dict(input=payload, registration_checks=read(self.root / CHECKS_PATH), status='qualified',
                        source_commit='a'*40, roundup_identifier=payload['roundup_identifier'],
                        editorial_date=day.isoformat(), intake={agent: {'issues': []} for agent in ('chatgpt', 'antigravity')})
        package = assemble(prepared, draft, datetime.fromisoformat(GENERATED_AT))
        self.assertEqual(inspect_package(package, datetime.fromisoformat(GENERATED_AT))['package_id'], package['package_id'])

    def test_cdt_and_cst_display(self):
        for timestamp, as_of, expected in [('2026-12-01T12:00:00-06:00', AS_OF, '12:00 PM CST'), ('2026-07-01T12:00:00-05:00', date(2026, 6, 24), '12:00 PM CDT')]:
            events = read(self.root / 'data/canonical-events.json')
            events[0]['start_datetime'] = timestamp
            write(self.root / 'data/canonical-events.json', events)
            events = assign(self.root, as_of)
            confirm(self.root, events, checked_at=('2026-06-25T13:00:00Z' if as_of.month == 6 else CHECKED_AT))
            folder = self.gen(as_of, '2026-06-25T13:05:00Z' if as_of.month == 6 else GENERATED_AT)
            self.assertIn(expected, (folder / 'linkedin-post.md').read_text())


if __name__ == '__main__':
    unittest.main()
