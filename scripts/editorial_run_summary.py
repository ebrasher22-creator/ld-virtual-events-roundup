"""Record the workflow result separately from the preparation process result."""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from pipeline import CENTRAL, dt


def summarize(path, now, job_status):
    record = json.loads(path.read_text()) if path.is_file() else {'outcome': 'failed', 'reason': 'Preparation did not record an outcome'}
    outcome = record['outcome']
    record['preparation_outcome'] = outcome
    if job_status != 'success' and outcome in {'generated', 'already_current', 'input_ready', 'input_current'}:
        record.update(outcome='failed', reason='A later workflow step failed; inspect the workflow jobs')
    record['workflow_status'] = job_status
    record['observed_at'] = now.isoformat()
    local = now.astimezone(CENTRAL)
    if outcome == 'generated':
        record['deadline_missed'] = local.date().isoformat() != record['preparation_date'] or local.hour >= 8
    elif outcome == 'already_current':
        generation = dt(record['generated_at']).astimezone(CENTRAL)
        record['deadline_missed'] = True if generation.hour >= 8 else None
    else:
        record['deadline_missed'] = True if local.hour >= 8 else None
    return record


if __name__ == '__main__':
    path = Path(sys.argv[1])
    record = summarize(path, datetime.now(CENTRAL), os.environ['JOB_STATUS'])
    rendered = json.dumps(record, indent=2)
    path.write_text(rendered + '\n')
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
        print('## Wednesday editorial preparation\n', file=summary)
        print(f"Outcome **{record['outcome']}**.", file=summary)
        if record['deadline_missed']:
            print('The 08:00 America/Chicago handoff deadline was missed.', file=summary)
        if record['outcome'] == 'generated':
            print("The validated package was persisted and uploaded for Eddie's final review.", file=summary)
        if record['outcome'] in {'input_ready', 'input_current'}:
            print('The qualified writing input is available on main. The current review package still requires validated captions.', file=summary)
        if record['outcome'] == 'already_current':
            print('The existing package passed validation. No duplicate artifact was uploaded.', file=summary)
        print('See the diagnostics artifact for the recorded outcome and timing.', file=summary)
