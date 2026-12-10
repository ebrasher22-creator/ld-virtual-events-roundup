"""Stage or independently read back an append-only publication banner pair."""
import argparse
import base64
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import unpack
from tempfile import TemporaryDirectory
from uuid import UUID
from zlib import crc32

from direct_editorial import SHA, api, read_ref, ref_for, retrieve
from editorial import REPOSITORY
from moda_banner import TEMPLATE, metadata
from pipeline import CENTRAL, dt

PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
ROUNDUP = re.compile(r'\d{4}/RW\d{2}_\d{4}-\d{2}-\d{2}_to_\d{4}-\d{2}-\d{2}')


def png_dimensions(png):
    if not png.startswith(PNG_SIGNATURE):
        raise ValueError('Expected PNG data')
    remaining = memoryview(png)[8:]
    dimensions = None
    has_data = False
    while len(remaining) >= 12:
        length, kind = unpack('>I4s', remaining[:8])
        payload = remaining[8:8 + length]
        if len(remaining) < length + 12:
            break
        checksum = unpack('>I', remaining[8 + length:12 + length])[0]
        if crc32(payload, crc32(kind)) != checksum:
            raise ValueError('PNG chunk checksum mismatch')
        if dimensions is None:
            if kind != b'IHDR' or length != 13:
                raise ValueError('Missing PNG image header')
            dimensions = unpack('>II', payload[:8])
        elif kind == b'IDAT':
            has_data = has_data or bool(length)
        elif kind == b'IEND' and not length and has_data and len(remaining) == 12:
            return dimensions
        remaining = remaining[12 + length:]
    raise ValueError('Incomplete or invalid PNG')


def source_details(package, instant, historical=False):
    data = metadata(package, instant)
    roundup = data['roundup_identifier']
    identity = data['source_identity']
    if not ROUNDUP.fullmatch(roundup) or not re.fullmatch(r'[0-9a-f]{64}', identity):
        raise ValueError('Invalid banner path identity')
    if not data['handoff_commit']:
        raise ValueError('A verified GitHub handoff commit is required')
    return {
        'roundup_identifier': roundup,
        'verified_package_id': identity,
        'source_commit': data['source_commit'],
        'handoff_commit': data['handoff_commit'],
        'date_range': data['display_date_range'],
        'qualified_event_count': data['event_count'],
        'verified_topic_highlights': data['topics'],
        'template_id': TEMPLATE,
        'generation_status': 'export_verified',
        'historical_review': historical,
        'warnings': ['Historical review material only'] if historical else [],
    }


def pair_path(source):
    return f"banners/{source['roundup_identifier']}/{source['verified_package_id']}"


def manifest_for(source, png, canvas_id, canvas_uuid):
    if not re.fullmatch(r'cvs_[0-9A-Z]{26}', canvas_id) or canvas_id == TEMPLATE:
        raise ValueError('Expected the generated Moda canvas ID')
    width, height = png_dimensions(png)
    if (width, height) != (1920, 1080):
        raise ValueError('Expected a 1920 × 1080 PNG')
    return dict(source, moda_canvas_id=canvas_id,
                editable_moda_url=f'https://moda.app/canvas/{UUID(canvas_uuid)}',
                png_width=width, png_height=height, png_sha256=sha256(png).hexdigest())


def validate_pair(source, png, manifest):
    url = manifest['editable_moda_url']
    expected = manifest_for(source, png, manifest['moda_canvas_id'], url.rsplit('/', 1)[-1])
    if manifest != expected:
        raise ValueError('Banner manifest, source identity or PNG checksum mismatch')
    return expected


def checked_pair(source, png, raw_manifest):
    if png is None and raw_manifest is None:
        return None
    if png is None or raw_manifest is None:
        raise ValueError('Partial banner pair. Inspect the existing files and recover through a reviewed PR.')
    return validate_pair(source, png, json.loads(raw_manifest))


def remote_file(path, commit):
    result = api(f'contents/{path}?ref={commit}', missing=True)
    if result is None:
        return None
    record = json.loads(result)
    if record['type'] != 'file':
        raise ValueError(f'Expected a regular GitHub file at {path}')
    if record['encoding'] == 'none':
        record = json.loads(api(f"git/blobs/{record['sha']}"))
    if record['encoding'] != 'base64':
        raise ValueError(f'Expected a GitHub file encoded as base64 at {path}')
    return base64.b64decode(record['content'])


def remote_pair(source, commit, read_file=remote_file):
    path = pair_path(source)
    return checked_pair(source, read_file(f'{path}/banner.png', commit),
                        read_file(f'{path}/manifest.json', commit))


def stage_pair(output, source, png, manifest):
    validate_pair(source, png, manifest)
    destination = output / pair_path(source)
    if destination.exists():
        image, record = destination / 'banner.png', destination / 'manifest.json'
        existing = checked_pair(source, image.read_bytes() if image.is_file() else None,
                                record.read_bytes() if record.is_file() else None)
        if existing != manifest:
            raise ValueError('Existing local pair differs from candidate')
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as scratch:
        pair = Path(scratch) / 'pair'
        pair.mkdir()
        (pair / 'banner.png').write_bytes(png)
        (pair / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n',
                                            encoding='utf-8')
        pair.rename(destination)
    return destination


def verified_source(handoff_date, historical=False):
    if handoff_date:
        entry = read_ref(ref_for(handoff_date))
        if entry is None:
            raise ValueError('Missing dated historical handoff for review')
        package, commit = entry
        generated = dt(package['generated_at'])
        if generated.astimezone(CENTRAL).date() != handoff_date:
            raise ValueError('Dated ref does not match package generation day')
        return source_details(dict(package, handoff_commit=commit),
                              generated + timedelta(seconds=1), historical=historical)
    instant = datetime.now(timezone.utc)
    return source_details(retrieve(instant), instant)


def protected_main():
    branch = json.loads(api('branches/main'))
    if not branch['protected']:
        raise ValueError('GitHub main is not protected')
    return branch['commit']['sha']


def asset_url(source, commit):
    return f'https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{pair_path(source)}/banner.png'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff-date', type=date.fromisoformat)
    parser.add_argument('--historical-review', action='store_true')
    sub = parser.add_subparsers(dest='command', required=True)
    prepare = sub.add_parser('prepare')
    prepare.add_argument('png', type=Path)
    prepare.add_argument('canvas_id')
    prepare.add_argument('canvas_uuid')
    prepare.add_argument('--output', type=Path, default=Path.cwd())
    review = sub.add_parser('validate-pr')
    review.add_argument('number', type=int)
    readback = sub.add_parser('readback')
    readback.add_argument('--commit')
    args = parser.parse_args()
    if args.historical_review and not args.handoff_date:
        parser.error('--historical-review requires --handoff-date')
    if (args.handoff_date and not args.historical_review and args.command == 'prepare'
            and args.handoff_date != datetime.now(CENTRAL).date()):
        parser.error('Production preparation needs the current Chicago editorial day')
    source = verified_source(args.handoff_date, args.historical_review)
    main_commit = protected_main()

    if args.command == 'validate-pr':
        pr = json.loads(api(f'pulls/{args.number}'))
        if (pr['state'] != 'open' or pr['base']['ref'] != 'main'
                or pr['head']['repo']['full_name'] != REPOSITORY or pr['changed_files'] != 2):
            raise ValueError('Expected an open same-repository PR adding only the banner pair')
        path = pair_path(source)
        files = json.loads(api(f'pulls/{args.number}/files'))
        if {(f['filename'], f['status']) for f in files} != {
            (f'{path}/banner.png', 'added'), (f'{path}/manifest.json', 'added')
        }:
            raise ValueError('PR must add exactly the package-specific PNG and manifest')
        if remote_pair(source, main_commit):
            raise ValueError('Banner pair already exists on protected main')
        commit = pr['head']['sha']
    else:
        commit = (args.commit or main_commit) if args.command == 'readback' else main_commit
        if not SHA.fullmatch(commit) or (commit != main_commit and
                api(f'compare/{commit}...{main_commit}', '--jq', '.status').strip()
                not in {'ahead', 'identical'}):
            raise ValueError('Readback commit is outside protected main history')
    existing = remote_pair(source, commit)
    if args.command == 'prepare':
        png = args.png.read_bytes()
        manifest = manifest_for(source, png, args.canvas_id, args.canvas_uuid)
        if existing is not None:
            if existing != manifest:
                raise ValueError('Protected main contains a different banner for this package')
            print(json.dumps(dict(existing, immutable_png_url=asset_url(source, commit)), indent=2))
            return
        print(stage_pair(args.output, source, png, manifest))
        return
    if existing is None:
        raise ValueError('Complete banner pair not found')
    result = dict(existing, commit=commit)
    if args.command == 'readback':
        result['immutable_png_url'] = asset_url(source, commit)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError, TypeError) as exc:
        raise SystemExit(str(exc)) from None
