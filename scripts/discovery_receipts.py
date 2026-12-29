"""Validate owner-reviewed discovery completion receipts on protected main."""
from datetime import date, timedelta
from pathlib import Path
import re
from uuid import UUID

from pipeline import CENTRAL, dt, fingerprint, read, target, url

AGENTS = ('chatgpt', 'antigravity')
DIRECTORY = 'discovery-receipts'
FIELDS = {'version', 'agent', 'execution_date', 'execution_id', 'roundup_identifier',
          'started_at', 'completed_at', 'source_commit', 'outcome', 'record_count',
          'evidence_urls', 'sha256'}


def validate_receipt(path, receipt):
    if not isinstance(receipt, dict) or set(receipt) != FIELDS or type(receipt['version']) is not int or receipt['version'] != 1:
        raise ValueError('Invalid receipt contract')
    agent = receipt['agent']
    day = date.fromisoformat(receipt['execution_date'])
    if (agent not in AGENTS or day.weekday() != 1
            or path.parent.name != agent or path.name != f'{day.isoformat()}.json'
            or receipt['roundup_identifier'] != target(day)):
        raise ValueError('Receipt identity, path, or roundup mismatch')
    execution = receipt['execution_id']
    if str(UUID(execution)) != execution:
        raise ValueError('Invalid receipt execution ID')
    start, end = (dt(receipt[key]) for key in ('started_at', 'completed_at'))
    if start > end or any(value.astimezone(CENTRAL).date() != day for value in (start, end)):
        raise ValueError('Receipt execution timestamps are outside the Tuesday cycle')
    if not re.fullmatch(r'[0-9a-f]{40}', receipt['source_commit']):
        raise ValueError('Invalid receipt source commit')
    if (receipt['outcome'] not in {'completed_zero', 'failed'} or type(receipt['record_count']) is not int
            or receipt['record_count'] != 0):
        raise ValueError('Invalid discovery completion outcome')
    links = receipt['evidence_urls']
    if not isinstance(links, list) or not 1 <= len(links) <= 20:
        raise ValueError('Receipt requires bounded execution or search evidence')
    for link in links:
        url(link)
    if receipt['sha256'] != fingerprint({k: v for k, v in receipt.items() if k != 'sha256'}):
        raise ValueError('Receipt checksum mismatch')
    return receipt


def read_receipts(root):
    receipts = {}
    execution_ids = set()
    for path in sorted((Path(root) / DIRECTORY).glob('*/*.json')):
        if path.is_symlink() or path.parent.is_symlink() or path.parent.parent.is_symlink():
            raise ValueError('Receipt must be a regular file in the repository')
        receipt = validate_receipt(path, read(path))
        key = (receipt['agent'], receipt['execution_date'])
        if key in receipts or receipt['execution_id'] in execution_ids:
            raise ValueError('Replayed receipt execution identity')
        receipts[key] = receipt
        execution_ids.add(receipt['execution_id'])
    return receipts


def cycle_receipt(receipts, agent, editorial_day):
    return receipts.get((agent, (editorial_day - timedelta(days=1)).isoformat()))
