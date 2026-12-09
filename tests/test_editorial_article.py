"""Article contract coverage through the real selector, assembler, and reader."""
from datetime import date, datetime, timedelta
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from direct_editorial import assemble, inspect_package
from editorial_input import build_input
from helpers import confirm
from pipeline import ROOT, fingerprint, read, target, write
from qualification import CHECKS_PATH, check_event, load_config


class ArticleTests(unittest.TestCase):
    def test_twenty_verified_events_and_reader_integrity(self):
        day = date(2027, 1, 6)
        now = datetime.fromisoformat('2027-01-06T12:30:00+00:00')
        events = []
        template = read(ROOT / 'tests/fixtures/chatgpt.json')[0]
        for number in range(20):
            events.append(dict(template, event_id=f'event{number:02d}', title=f'Learning design workshop {number}',
                               start_datetime=f'2027-01-12T12:{number:02d}:00-06:00',
                               end_datetime='2027-01-12T13:00:00-06:00', timezone='America/Chicago',
                               roundup_week=target(day),
                               registration_url=f'https://example.org/register/{number}',
                               summary=('Explore a practical approach to learning design. ' * 12).strip()))
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            shutil.copytree(ROOT / 'config', root / 'config')
            shutil.copytree(ROOT / 'templates', root / 'templates')
            write(root / 'data/canonical-events.json', events)
            confirm(root, events)
            checks = read(root / CHECKS_PATH)
            for row in checks.values():
                row['checked_at'] = now.isoformat()
            write(root / CHECKS_PATH, checks)
            payload = build_input(root, day, now.isoformat(), 'a' * 40, article=True)
        intake = {agent: dict(accepted_prs=[number], pending_prs=[], issues=[])
                  for number, agent in enumerate(('chatgpt', 'antigravity'), 1)}
        prepared = dict(status='qualified', source_commit='a' * 40, editorial_date=day.isoformat(),
                        roundup_identifier=target(day), intake=intake, input=payload, registration_checks=checks)
        draft = dict(format_version=1, roundup_identifier=target(day),
                     editorial_input_sha256=payload['editorial_input_sha256'],
                     article_summary='A collection of learning design workshops.',
                     opening='Where could a different approach to learning design help your team?',
                     closing='Which design question would you bring to a workshop?')
        package = assemble(prepared, draft, now)
        self.assertEqual(len(package['included_events']), 20)
        self.assertGreater(len(package['article_body']), 3000)
        for event in payload['events']:
            self.assertEqual(package['article_body'].count(event['required_fact_block']), 1)
        self.assertEqual(inspect_package(package, now), package)
        for old, new in [('Hosted by', 'Sponsored by'), ('12:00 PM', '11:00 PM'),
                         ('Pricing not listed', 'Free'), ('/register/19', '/register/99')]:
            changed = dict(package, article_body=package['article_body'].replace(old, new, 1))
            changed.pop('package_id')
            changed['package_id'] = fingerprint(changed)
            with self.assertRaisesRegex(ValueError, 'differs'):
                inspect_package(changed, now)
        with self.assertRaisesRegex(ValueError, 'Stale'):
            inspect_package(package, now + timedelta(days=7))

    def test_trusted_organizer_pages_and_blocked_external_forms(self):
        registry = load_config(ROOT)['trusted_organizers']
        records = read(ROOT / 'data/canonical-events.json')
        cases = [
            ('franklincovey.com', 'Plant Floor', 'December 16, 2026 1:00 PM EST', True),
            ('ispringsolutions.com', 'Training on the Clock', 'Event date: December 22, 2026 5:00 PM AEDT', False),
            ('learningguild.com', 'Microlearning + Mobile', 'December 15, 2026 12:00 PM EST', True),
            ('trainingmagnetwork.com', 'Before You Train', 'December 15, 2026 12:00 PM Pacific / 3:00 PM Eastern', True),
            ('chieflearningofficer.com', 'What Employees Want', 'December 16, 2026 2:00 PM CST', True),
        ]
        for domain, title, schedule, expected in cases:
            with self.subTest(domain=domain):
                event = next(row for row in records if title in row['title'])
                original = fingerprint(event)
                for future in (False, True):
                    row = dict(event, title='A New Learning Workshop') if future else event
                    dest = row['registration_url']
                    linked = dest + ('&' if '?' in dest else '?') + 'utm_source=organizer'
                    body = f"<h1>{row['title']}</h1> Online webinar {schedule} <a href='{linked}'>Register</a>"
                    def fetch(address):
                        official = address == row['event_url']
                        return dict(status=200 if official else 403, body=body if official else '',
                                    final_url=address, error=None)
                    check = check_event(row, fetch, trusted_organizers=registry, secondary_limit=0)
                    self.assertEqual(check['classification'] == 'confirmed', expected)
                    if not expected:
                        self.assertEqual(check['classification'], 'material_date_conflict')
                    if domain == 'chieflearningofficer.com':
                        self.assertEqual(check['registration_destination'], linked)
                self.assertEqual(fingerprint(event), original)
