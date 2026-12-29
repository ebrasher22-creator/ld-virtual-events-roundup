from datetime import date, datetime, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from direct_editorial import intake_state, prepare, report_blocker, retrieve
from discovery_receipts import read_receipts
from editorial import sha_file
from pipeline import fingerprint, target, write

TUESDAY = date(2026, 12, 22)
WEDNESDAY = date(2026, 12, 23)
NOW = datetime(2026, 12, 23, 12, 30, tzinfo=timezone.utc)


class ReceiptsTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.record = {'provenance_test': 'fixture'}
        write(self.root / 'data/canonical-events.json',
              [{'submissions': [{'sha256': fingerprint(self.record)}]}])

    def receipt(self, agent, day=TUESDAY, **fields):
        receipt = dict(version=1, agent=agent, execution_date=day.isoformat(),
                       execution_id=str(uuid4()), roundup_identifier=target(day),
                       started_at=f'{day}T07:00:00-06:00', completed_at=f'{day}T07:10:00-06:00',
                       source_commit='a' * 40, outcome='completed_zero', record_count=0,
                       evidence_urls=['https://example.org/search-evidence'])
        receipt.update(fields)
        if 'sha256' not in receipt:
            receipt['sha256'] = fingerprint(receipt)
        write(self.root / f'discovery-receipts/{agent}/{day}.json', receipt)
        return receipt

    def accepted(self, agent, number, outcome='accepted'):
        file = f'intake/{agent}/{TUESDAY}.json'
        write(self.root / file, [self.record])
        write(self.root / f'reports/intake-processing/{number}.json',
              dict(processed_at=NOW.isoformat(), pull_requests=[
                  dict(agent=agent, branch=f'intake/{agent}-{TUESDAY}-fixture', number=number,
                       outcome=outcome, files=[dict(file=file, sha256=sha_file(self.root / file))])]))

    def state(self, open_prs=()):
        return intake_state(self.root, WEDNESDAY, open_prs)

    def test_two_accepted_and_retry(self):
        self.accepted('chatgpt', 1)
        self.accepted('antigravity', 2)
        self.assertEqual(self.state(), self.state())
        self.assertEqual({row['outcome'] for row in self.state().values()}, {'accepted_persisted'})

    def test_accepted_and_zero_then_conflict(self):
        self.accepted('chatgpt', 1)
        self.receipt('antigravity')
        self.assertEqual(self.state()['antigravity']['issues'], [])
        self.assertEqual(self.state()['antigravity']['outcome'], 'completed_zero')
        self.accepted('antigravity', 2)
        self.assertIn('conflicts', self.state()['antigravity']['issues'][0])

    def test_both_zero_pass_preflight_but_no_article_without_eligible_events(self):
        self.receipt('chatgpt')
        self.receipt('antigravity')
        self.assertTrue(all(not row['issues'] for row in self.state().values()))
        with patch('direct_editorial.git', return_value='a' * 40), \
                patch('direct_editorial.POLICY_PATHS', ()), \
                patch('direct_editorial.read', side_effect=[[], []]), \
                patch('direct_editorial.intake_state', return_value=self.state()), \
                patch('direct_editorial.observe_fetch', return_value=(None, {})), \
                patch('direct_editorial.run_checks'), patch('direct_editorial.attach_observations'), \
                patch('direct_editorial.build_input', return_value={'export_status': 'blocked'}):
            self.assertIn('No events qualified', prepare(self.root, NOW, [], fetcher=lambda *_: None,
                                                        article=True)['reason'])

    def test_missing_failed_pending_and_delayed_acceptance(self):
        self.assertEqual(self.state()['chatgpt']['outcome'], 'execution_not_observed')
        self.receipt('chatgpt', outcome='failed')
        self.assertEqual(self.state()['chatgpt']['outcome'], 'execution_failed')
        self.accepted('antigravity', 3, outcome='quarantined')
        self.assertEqual(self.state()['antigravity']['outcome'], 'validation_or_ingestion_failed')
        pending = [{'number': 4, 'head': {'ref': f'intake/antigravity-{TUESDAY}-fixture'}}]
        self.assertEqual(self.state(pending)['antigravity']['outcome'], 'pending_persistence')
        self.accepted('antigravity', 4)
        self.assertEqual(self.state(pending)['antigravity']['outcome'], 'accepted_persisted')

    def test_tampering_incorrect_identity_week_and_stale(self):
        for fields in ({'sha256': '0' * 64}, {'roundup_identifier': 'other'}):
            self.receipt('chatgpt', **fields)
            with self.assertRaises(ValueError):
                read_receipts(self.root)
        record = self.receipt('chatgpt')
        write(self.root / f'discovery-receipts/antigravity/{TUESDAY}.json', record)
        with self.assertRaisesRegex(ValueError, 'identity'):
            read_receipts(self.root)
        for path in (self.root / 'discovery-receipts').glob('*/*.json'):
            path.unlink()
        self.receipt('chatgpt', date(2026, 12, 15))
        self.assertEqual(self.state()['chatgpt']['outcome'], 'execution_not_observed')

    def test_replay_rejected(self):
        receipt = self.receipt('chatgpt')
        self.receipt('antigravity', execution_id=receipt['execution_id'])
        with self.assertRaisesRegex(ValueError, 'Replayed'):
            read_receipts(self.root)

    def test_missing_handoff_and_idempotent_application_diagnostic(self):
        with patch('direct_editorial.read_ref', return_value=None):
            with self.assertRaisesRegex(ValueError, 'Missing ready package'):
                retrieve(NOW)
        execution_id = str(uuid4())
        with patch('direct_editorial.git', return_value='a' * 40), \
                patch('direct_editorial.api', return_value='a' * 40), \
                patch('direct_editorial.retrieve', return_value={}), \
                patch('direct_editorial.read_ref', side_effect=[None, ({}, 'b' * 40)]), \
                patch('direct_editorial.store_ref') as store:
            for _ in range(2):
                report_blocker(self.root, NOW, None, 'Qualification unavailable',
                               execution_id=execution_id, stage='intake_preflight',
                               started_at='2026-12-23T06:25:00-06:00', reason_code='qualification_failed')
        self.assertEqual(store.call_count, 1)
        packet = store.call_args.args[1]
        self.assertEqual(packet['application_diagnostic'],
                         dict(execution_id=execution_id, last_completed_stage='intake_preflight',
                              started_at='2026-12-23T06:25:00-06:00', reason_code='qualification_failed'))
        self.assertEqual(packet['generated_at'], NOW.isoformat())
