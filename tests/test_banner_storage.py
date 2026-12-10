import json
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zlib import compress, crc32

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from banner_storage import checked_pair, manifest_for, pair_path, remote_pair, stage_pair, verified_source


def png(width=1920):
    def chunk(kind, data):
        return pack('>I', len(data)) + kind + data + pack('>I', crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', pack('>IIBBBBB', width, 1080, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', compress(bytes((width + 1) * 1080))) + chunk(b'IEND', b''))


class BannerStorageTests(unittest.TestCase):
    def setUp(self):
        self.source = dict(roundup_identifier='2026/RW51_2026-12-13_to_2026-12-19',
                           verified_package_id='a' * 64, source_commit='b' * 40,
                           handoff_commit='c' * 40, historical_review=False)
        self.png = png()
        self.canvas = ('cvs_7RXP1KPZWV81ATJBM75X5YS48C', 'f8ed833b-7f9b-4055-a92e-872f4bec910c')
        self.manifest = manifest_for(self.source, self.png, *self.canvas)

    def test_reuse_after_success_and_read_back_at_one_commit(self):
        path = pair_path(self.source)
        blobs = {f'{path}/banner.png': self.png, f'{path}/manifest.json': json.dumps(self.manifest)}
        commit = 'd' * 40

        def read_at(path, revision):
            self.assertEqual(revision, commit)
            return blobs.get(path)

        self.assertEqual(remote_pair(self.source, commit, read_at), self.manifest)
        changed = dict(self.source, verified_package_id='e' * 64)
        self.assertIsNone(remote_pair(changed, commit, read_at))

    def test_reject_changed_source_checksum_canvas_and_dimensions(self):
        for field, value in [('handoff_commit', 'e' * 40), ('png_sha256', 'f' * 64),
                             ('historical_review', True), ('editable_moda_url', 'https://bad.test/x')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                checked_pair(self.source, self.png, json.dumps(dict(self.manifest, **{field: value})))
        with self.assertRaisesRegex(ValueError, '1920'):
            manifest_for(self.source, png(1919), *self.canvas)
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            manifest_for(self.source, self.png[:-12], *self.canvas)

    def test_atomic_pair_repeat_and_partial_conflict(self):
        with TemporaryDirectory() as scratch:
            output = Path(scratch)
            path = stage_pair(output, self.source, self.png, self.manifest)
            self.assertEqual(stage_pair(output, self.source, self.png, self.manifest), path)
            (path / 'manifest.json').unlink()
            with self.assertRaisesRegex(ValueError, 'Partial'):
                stage_pair(output, self.source, self.png, self.manifest)
            self.assertEqual((path / 'banner.png').read_bytes(), self.png)
            self.assertFalse((path / 'manifest.json').exists())
            with self.assertRaisesRegex(ValueError, 'Partial'):
                checked_pair(self.source, None, json.dumps(self.manifest))

    def test_storage_stops_when_direct_reader_has_no_package(self):
        with patch('banner_storage.retrieve', side_effect=ValueError('Missing ready package')):
            with self.assertRaisesRegex(ValueError, 'Missing ready package'):
                verified_source(None)

    def test_historical_review_requires_dated_handoff(self):
        from datetime import date
        with patch('banner_storage.read_ref', return_value=None):
            with self.assertRaisesRegex(ValueError, 'Missing dated historical handoff'):
                verified_source(date(2026, 12, 9))
