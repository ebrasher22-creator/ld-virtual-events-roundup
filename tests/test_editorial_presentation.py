"""Versioned presentation keeps facts and provenance protected in both captions."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from editorial_presentation import apply_presentation, heading_for, sentence_from_summary
from pipeline import ROOT, fingerprint, read
from validate_work_caption import check_submission


class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.rules = read(ROOT / 'config/editorial-rules.yml')
        self.brand = read(ROOT / 'config/branding.yml')
        self.specs = read(ROOT / 'config/editorial-presentations.yml')['events']

    def event(self, key, index=0, corroborate=True):
        spec = self.specs.get(key, {})
        observation = dict(source_url=spec.get('source_url'), page_sha256='a'*64,
                           excerpts=spec.get('evidence', []) + spec.get('pricing', {}).get('evidence', []))
        return dict(event_id=key, title=f'Learning design session {index}', organizer='Example Association',
                    event_format='virtual', start_datetime='2026-12-08T12:00:00-06:00',
                    summary='Review learning design and feedback practices. Consider how they can fit your team.',
                    topics=['learning design'], price_label='Pricing not listed',
                    registration_url=f'https://example.org/register/{index}?session={index}',
                    registration_evidence=dict(pages=[dict(page_sha256='a'*64 if corroborate else 'b'*64)],
                                               editorial_presentation=observation))

    def payload(self, events):
        payload = dict(format_version=2, roundup_identifier='2026/RW50_2026-12-06_to_2026-12-12',
                       events=events, constraints={'character_limit': 3000}, brand={},
                       editorial_advisories={'pricing': []})
        result = apply_presentation(payload, self.rules, self.brand, self.specs, [e['event_id'] for e in events])
        return dict(result, editorial_input_sha256=fingerprint(result))

    def draft(self, payload, tags=''):
        def render(version):
            return '\n\n'.join([payload['required_heading'], 'Where does feedback fit in learning design?',
                               *(e['caption_blocks'][version] for e in payload['events']),
                               'How do you use learning design at work?', *([tags] if tags else [])])
        return dict(format_version=1, roundup_identifier=payload['roundup_identifier'],
                    editorial_input_sha256=payload['editorial_input_sha256'],
                    full_caption=render('full'), compact_caption=render('compact'))

    def test_reader_heading_across_year(self):
        self.assertEqual(heading_for(self.brand['name'], '2026/RW50_2026-12-06_to_2026-12-12'),
                         'Next Week in L&D | December 6–12, 2026')
        self.assertEqual(heading_for(self.brand['name'], '2027/RW01_2026-12-27_to_2027-01-02'),
                         'Next Week in L&D | December 27, 2026–January 2, 2027')

    def test_current_official_details_or_conservative_fallback(self):
        ama = self.event('evt_f54d77bce20ef96e')
        appr = self.event('evt_e6095bb91d6653a6', 1)
        seramount = self.event('evt_d04def1d49153aad', 2, corroborate=False)
        payload = self.payload([ama, appr, seramount])
        first, second, third = payload['events']
        self.assertEqual(first['price_label'], 'Paid: $125 members / $250 nonmembers')
        self.assertEqual(first['intended_audience'], 'Marketing managers')
        self.assertEqual(second['intended_audience'], 'Pretrial services supervisors')
        self.assertEqual(third['price_label'], 'Pricing not listed')
        self.assertNotIn('intended_audience', third)
        for e in payload['events']:
            for version, block in e['caption_blocks'].items():
                for fact in (e['title'], '12:00 PM CST', e['organizer'], e['price_label'],
                             e['registration_url'], e['session_format']):
                    self.assertIn(fact, block, version)
                self.assertNotIn('…', block)
        draft = self.draft(payload)
        self.assertFalse(check_submission(payload, draft, payload))
        for change in ('12:00 PM CST', 'Marketing managers', '$125', '?session=0', 'Virtual training'):
            bad = dict(draft, full_caption=draft['full_caption'].replace(change, 'incorrect', 1))
            self.assertTrue(check_submission(payload, bad, payload), change)

    def test_seven_event_stress_opening_and_hashtag_rules(self):
        payload = self.payload([self.event(str(i), i) for i in range(7)])
        self.assertEqual(len(payload['events']), 7)
        draft = self.draft(payload, ' '.join(self.brand['direct_hashtags']))
        self.assertFalse(check_submission(payload, draft, payload))
        self.assertLess(len(draft['compact_caption']), len(draft['full_caption']))
        bad = dict(draft, full_caption=draft['full_caption'].replace('Where does feedback fit in learning design?', 'Make time for growth.'))
        self.assertTrue(check_submission(payload, bad, payload))
        self.assertTrue(check_submission(payload, dict(draft, full_caption=draft['full_caption'] + ' #Extra'), payload))
        self.assertTrue(check_submission(payload, dict(draft, compact_caption=draft['full_caption']), payload))
        self.assertTrue(check_submission(payload, dict(draft, full_caption=draft['full_caption'] + 'x'*3000), payload))

    def test_complete_relevance_and_exact_event_capacity_accounting(self):
        seed = self.event('long')
        seed['summary'] = 'Dr. Rivera examines workplace feedback. ' + 'Long material '*60
        self.assertEqual(sentence_from_summary(seed, 80), 'Dr. Rivera examines workplace feedback.')
        events = [dict(self.event(str(i), i), title='Learning design ' + 'Long title '*16 + str(i))
                  for i in range(12)]
        payload = self.payload(events)
        self.assertEqual(len(payload['qualified_event_ids']), 12)
        self.assertEqual(len(payload['unselected_qualified_event_ids']) + len(payload['events']), 12)
        self.assertTrue(payload['unselected_qualified_event_ids'])
