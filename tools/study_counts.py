"""Describe each study in its own units, directly from the retained row ledgers."""
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DL = ROOT / 'web/downloads/blueprintbench'


def calls(rows):
    states = Counter(r['state'] for r in rows)
    if set(states) - {'completed', 'incomplete', 'fail', 'not_run'}:
        raise ValueError(f'Unmapped execution state: {states}')
    return dict(assigned=len(rows), completed=states['completed'],
                incomplete_or_failed=states['incomplete'] + states['fail'],
                not_dispatched=states['not_run'])


def unique_index(rows, fields):
    index = {tuple(r[k] for k in fields): r for r in rows}
    if len(index) != len(rows):
        raise ValueError(f'Duplicate {fields} in the study ledger')
    return index


def build():
    digests = {}

    def read(p):
        raw = p.read_bytes()
        digests[p.relative_to(ROOT).as_posix()] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    board = read(DL / 'leaderboard-data.json')
    policy = board['internal']
    proc = read(DL / 'next-cycle-results.json')['analysis']['attempts']
    gen = read(DL / 'generation-results.json')
    gen_rows = gen['analysis']['rows']
    records = [r for r in policy['records'] if r['track'] == 'verification']
    key = ('model', 'case', 'repetition')
    v = unique_index(policy['verification_rows'], key)
    rec = unique_index(records, key)
    if rec.keys() != v.keys():
        raise ValueError('Verification assignments and result rows do not match')
    missing = Counter()
    assigned = matched = received = 0
    for k, row in v.items():
        judgments = row['judgments']
        unique_index(judgments, ('id',))
        n = row['assigned_probes'] - len(judgments)
        if n < 0 or n != len(row['missing']):
            raise ValueError(f'Incomplete item accounting: {k}')
        missing[rec[k]['state']] += n
        assigned += row['assigned_probes']
        matched += sum(j['correct'] for j in judgments)
        received += len(judgments)

    def outcomes(unit):
        totals = {key: sum(r[f'{key}_{unit}'] for r in gen_rows)
                  for key in ('assigned','assessed','matched','disagreed','missing','unassessed')}
        if (totals['matched'] + totals['disagreed'] != totals['assessed']
                or sum(totals[k] for k in ('assessed','missing','unassessed')) != totals['assigned']):
            raise ValueError(f'Generation {unit} denominator mismatch')
        return totals

    workflow = [r for r in proc if r['track'] == 'workflow']
    cancelled = read(ROOT / 'internal_tests/2026-11-11-real-procurement/supplemental-google-ai-studio/cancellation.json')
    if not cancelled['exclude_from_primary_analysis'] or cancelled['dispatched_calls'] != 0:
        raise ValueError('Reassess scope of supplemental generation')
    hist = board['historical']['models']
    local = Counter()
    for p in sorted((ROOT / 'internal_tests/2026-11-14-review-agent').glob('*/report.json')):
        local.update(i['status'] for i in read(p)['items'])
    if set(local) != {'advisory_contract_valid','transport_failed'}:
        raise ValueError('Unexpected review-agent evidence states')
    return {
        'scope': 'Descriptive study counts; no cross-study score or quality rank.',
        'policy': {
            'configurations': len(policy['configurations']), 'calls': calls(policy['records']),
            'verification_calls': calls(records),
            'statements': dict(assigned=assigned, received=received, matches_draft=matched,
                               disagreements=received-matched, missing=assigned-received,
                               missing_by_verification_call_state=dict(sorted(missing.items())))},
        'process': {'calls': calls(proc), 'workflow_outputs': {
            'assigned': len(workflow), 'structurally_valid': sum(r['structural_valid'] for r in workflow)}},
        'generation': {'configurations': len(gen['models']), 'calls': calls(gen_rows),
                       'cancelled_supplement_dispatched': cancelled['dispatched_calls'],
                       'scenarios': outcomes('scenarios'), 'decisions': outcomes('decisions')},
        'separate_diagnostics': {
            'historical_adapter': {k: sum(r[k] for r in hist) for k in ('assigned','attempted','completed','not_run')},
            'review_agent_2026_11_14': dict(assigned=sum(local.values()), **local)},
        'independently_qualified_results': board['qualified_count'],
        'source_sha256': digests}
