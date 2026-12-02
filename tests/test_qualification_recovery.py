"""Independent event and registration verification, including bounded official recovery."""
from datetime import datetime
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from pipeline import ROOT, fingerprint, read
from qualification import PublicRedirect, check_event, qualification, verification_outcome
from helpers import GENERATED_AT


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.event = dict(read(ROOT / 'tests/fixtures/chatgpt.json')[0], event_id='example')
        self.event_page = self.event['event_url']
        self.registration = self.event['registration_url']
        self.organizer = self.event['organizer_url']
        self.calendar = self.organizer.rstrip('/') + '/calendar/current'
        self.alternate = self.organizer.rstrip('/') + '/register/current'
        self.title = self.event['title']
        self.full = f'{self.title} Example Association webinar December 1, 2026 12:00 PM CST'
        self.ref = datetime.fromisoformat(GENERATED_AT)

    def run_pages(self, pages, limit=3):
        calls = []

        def fetch(target):
            calls.append(target)
            resulting = pages.get(target, (404, ''))
            status, body = resulting[:2]
            return dict(status=status, body=body, final_url=resulting[2] if len(resulting) == 3 else target,
                        error=resulting[3] if len(resulting) == 4 else None)

        check = check_event(self.event, fetch, GENERATED_AT, limit)
        problems, warnings = qualification(self.event, reference=self.ref, checks={self.event['event_id']: check})
        return check, verification_outcome(problems), problems, warnings, calls

    def registration_link(self, destination=None):
        return f'<a href="{destination or self.registration}">Register</a>'

    def test_verified_official_page_when_form_is_blocked_or_unreadable(self):
        original = fingerprint(self.event)
        for code, body in [(403,''), (429,''), (200,'<script>renderRegistration()</script>'), (None,'')]:
            with self.subTest(code=code):
                check, status, _, warnings, calls = self.run_pages({
                    self.event_page: (200, self.full + self.registration_link()),
                    self.registration: (code, body),
                })
                self.assertEqual(status, 'verified')
                self.assertEqual(check['registration_destination'], self.registration)
                self.assertEqual(set(check['fact_sources'].values()), {self.event_page})
                self.assertIn('registration_access:' + check['registration_access'], warnings)
                self.assertEqual(len(calls), 2)
                self.assertEqual(fingerprint(self.event), original)

    def test_missing_form_without_authoritative_link_is_unresolved(self):
        for status, body in [(403, self.full), (404, self.full + self.registration_link()), (410, self.title)]:
            with self.subTest(status=status):
                check, result, reasons, _, _ = self.run_pages({
                    self.event_page: (200, body), self.registration: (status, ''),
                })
                self.assertEqual(result, 'needs_review')
                self.assertIsNone(check['registration_destination'])
                self.assertTrue(reasons)

    def test_secondary_source_establishes_missing_time_and_timezone(self):
        page = self.title + ' Example Association webinar December 1, 2026 '
        page += self.registration_link() + f'<a href="{self.calendar}">Events calendar</a>'
        check, status, _, _, calls = self.run_pages({
            self.event_page: (200, page), self.registration: (403, ''),
            self.calendar: (200, self.title + ' Start time: 12:00 PM CST'),
        })
        self.assertEqual(status, 'verified')
        self.assertNotEqual(check['initial_classification'], 'confirmed')
        self.assertEqual(check['fact_sources']['time'], self.calendar)
        self.assertEqual(check['fact_sources']['date'], self.event_page)
        self.assertEqual(len(calls), 3)

    def test_bounded_recovery_and_third_party_pages_cannot_supply_facts(self):
        links = ''.join(f'<a href="{self.calendar}/{n}">Events calendar</a>' for n in range(8))
        links += '<a href="https://aggregator.example.net/events">Events calendar</a>'
        _, status, _, _, calls = self.run_pages({
            self.event_page: (200, self.title + links), self.registration: (403, ''),
        }, limit=2)
        self.assertEqual(status, 'needs_review')
        self.assertEqual(len(calls), 4)
        self.assertNotIn('https://aggregator.example.net/events', calls)

    def test_verified_official_alternative_for_broken_original(self):
        check, status, _, warnings, _ = self.run_pages({
            self.event_page: (200, self.full + self.registration_link(self.alternate)),
            self.registration: (404, ''),
            self.alternate: (200, self.title + ' Event registration'),
        })
        self.assertEqual(status, 'verified')
        self.assertEqual(check['registration_destination'], self.alternate)
        self.assertEqual(check['registration_access'], 'not_found')
        self.assertIn('verified_official_registration_alternative', warnings)

    def test_explicit_cancellation_and_material_schedule_contradictions(self):
        for ending, reason in [(' This event has been cancelled.', 'event_cancelled'),
                               (' Event date: December 2, 2026', 'material_date_conflict'),
                               (' Start time: 12:00 PM PST', 'material_time_conflict')]:
            with self.subTest(reason=reason):
                _, result, reasons, _, _ = self.run_pages({
                    self.event_page: (200, self.full + ending), self.registration: (200, self.full),
                })
                self.assertEqual(result, 'rejected')
                self.assertIn('registration_check:' + reason, reasons)

    def test_same_url_is_fetched_once_and_stale_checks_remain_blocking(self):
        self.event['registration_url'] = self.event_page
        check, status, _, _, calls = self.run_pages({self.event_page: (200, self.full)})
        self.assertEqual(status, 'verified')
        self.assertEqual(calls, [self.event_page])
        check['checked_at'] = '2026-11-01T00:00:00+00:00'
        reasons, _ = qualification(self.event, reference=self.ref, checks={self.event['event_id']: check})
        self.assertIn('registration_check_too_old', reasons)

    def test_untrusted_or_unsafe_redirect_never_becomes_usable(self):
        for result in [(200, self.full, 'https://unrelated.example.net/other'),
                       (None, '', self.registration, 'unsafe_destination')]:
            with self.subTest(result=result):
                check, status, _, _, _ = self.run_pages({
                    self.event_page: (200, self.full + self.registration_link()), self.registration: result,
                })
                self.assertEqual(status, 'needs_review')
                self.assertIsNone(check['registration_destination'])
        with patch('qualification.socket.getaddrinfo', return_value=[(None,None,None,None,('127.0.0.1',80))]):
            with self.assertRaisesRegex(ValueError, 'Nonpublic'):
                PublicRedirect().redirect_request(Request('https://example.org'), None, 302, '', {}, 'http://localhost/')
