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
from pipeline import ROOT, dt, fingerprint, read, target, week, write
from qualification import CHECKS_PATH, check_event, load_config


class ArticleTests(unittest.TestCase):
    def test_twenty_verified_events_and_reader_integrity(self):
        day = date(2027, 1, 6)
        now = datetime.fromisoformat('2027-01-06T12:30:00+00:00')
        events = []
        template = read(ROOT / 'tests/fixtures/chatgpt.json')[0]
        for number in range(20):
            events.append(dict(template, event_id=f'event{number:02d}', title=f'Learning design and AI workshop {number}',
                               start_datetime=f'2027-01-12T12:{number:02d}:00-06:00',
                               end_datetime='2027-01-12T13:00:00-06:00', timezone='America/Chicago',
                               roundup_week=target(day), topics=['AI', 'Instructional design'],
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
        from moda_banner import edit_program, metadata
        # The direct reader adds transport provenance after verifying the signed fields.
        banner = metadata(dict(package, handoff_commit='a' * 40), now)
        self.assertEqual(banner['handoff_commit'], 'a' * 40)
        with self.assertRaisesRegex(ValueError, 'Package identity checksum mismatch'):
            metadata(dict(package, package_id='0' * 64, handoff_commit='a' * 40), now)
        with self.assertRaisesRegex(ValueError, 'intake pending'):
            metadata({'status': 'incomplete', 'reason': 'intake pending'}, now)
        self.assertEqual(banner['event_count'], 20)
        self.assertEqual(banner['topics'], ['AI', 'Learning Design'])
        self.assertIn(package['package_id'], banner['canvas_name'])
        from unittest.mock import patch
        with patch('moda_banner.THEMES', {'AI': r'\bai\b'}):
            narrow = metadata(package, now)
        with patch('moda_banner.THEMES', {}):
            no_topics = metadata(package, now)
        self.assertEqual(narrow['topics'], ['AI'])
        self.assertEqual(no_topics['topics'], [])
        self.assertEqual(narrow['source_identity'], no_topics['source_identity'])

        width = 'page:\n  size[2]: 1920,1080\n'
        dsl = width + ''.join(
            f'  - id: {node}\n    htmlContent: <p style="color: black">{value}</p>\n'
            f'    metadata:\n      name: {name}\n'
            for node, name, value in [('n1', 'date-range', banner['display_date_range']),
                                      ('n2', 'count', '7'), ('n3', 'topics', 'AI'),
                                      ('n4', 'headline', 'Next Week in L&amp;D')])
        edits = edit_program(banner, dsl)
        self.assertIn('20</p>', edits)
        self.assertIn('AI · Learning Design</p>', edits)
        self.assertNotIn('"n1"', edits)
        self.assertNotIn('"n4"', edits)
        updated_dsl = dsl.replace('>7</p>', '>20</p>').replace('>AI</p>', '>AI · Learning Design</p>')
        self.assertEqual(edit_program(banner, updated_dsl), '')
        self.assertIn('>AI</p>', edit_program(narrow, updated_dsl))
        self.assertIn('></p>', edit_program(no_topics, updated_dsl))
        empty_dsl = updated_dsl.replace('>AI · Learning Design</p>', '><br></p>')
        self.assertEqual(edit_program(no_topics, empty_dsl), '')

        with self.assertRaisesRegex(ValueError, 'exactly one node'):
            edit_program(banner, dsl.replace('name: count', 'name: other'))

        from jarvis_article import write_article_copy
        with TemporaryDirectory() as scratch:
            output = Path(scratch) / 'copy'
            write_article_copy(package, output)
            html = (output / 'article.html').read_text()
            text = (output / 'article.txt').read_text()
        self.assertEqual(text, '\n\n'.join(package[key] for key in (
            'article_title', 'article_summary', 'article_body')) + '\n')
        self.assertEqual(html.count('<h3>'), 20)
        self.assertEqual(html.count('<a href='), 20)
        for event in payload['events']:
            self.assertIn(f'href="{event["registration_url"]}"', html)
        for copy in (text, html):
            self.assertNotIn(package['package_id'], copy)
            self.assertNotIn(package['source_commit'], copy)
        for old, new in [('Hosted by', 'Sponsored by'), ('12:00 PM', '11:00 PM'),
                         ('Pricing not listed', 'Free'), ('/register/19', '/register/99')]:
            changed = dict(package, article_body=package['article_body'].replace(old, new, 1))
            changed.pop('package_id')
            changed['package_id'] = fingerprint(changed)
            with self.assertRaisesRegex(ValueError, 'differs'):
                inspect_package(changed, now)
        from editorial_article import article_fields
        oversized = dict(payload, events=[dict(event, summary='Word ' * 1500)
                                          for event in payload['events']])
        with self.assertRaisesRegex(ValueError, 'publishing ceiling'):
            article_fields(oversized, draft)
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

    def test_resolved_schedule_changes_week_without_changing_raw_record(self):
        event = next(row for row in read(ROOT / 'data/canonical-events.json')
                     if row['title'].startswith('Training on the Clock:'))
        original = fingerprint(event)
        registry = load_config(ROOT)['trusted_organizers']
        body = f"<h1>{event['title']}</h1> Online webinar Event date: December 22, 2026 12:00 PM EST"

        def fetch(address):
            return dict(status=200, body=body, final_url=address, error=None)

        # Synthetic schedule, representing a separately reviewed correction.
        change = dict(event, start_datetime='2026-12-22T12:00:00-05:00',
                      end_datetime='2026-12-22T13:00:00-05:00', timezone='America/New_York')
        change['roundup_week'] = week(dt(change['start_datetime']))
        original_check = check_event(event, fetch, trusted_organizers=registry, secondary_limit=0)
        corrected_check = check_event(change, fetch, trusted_organizers=registry, secondary_limit=0)
        self.assertEqual(original_check['classification'], 'material_date_conflict')
        self.assertEqual(corrected_check['classification'], 'confirmed')
        self.assertNotEqual(original_check['record_key'], corrected_check['record_key'])
        self.assertTrue(change['roundup_week'].startswith('2026/RW52_'))
        self.assertEqual(change['event_id'], event['event_id'])
        self.assertEqual(change['submissions'], event['submissions'])
        self.assertEqual(fingerprint(event), original)
