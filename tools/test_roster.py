import csv
import io
import json
import unittest
import build_roster as r


class RosterTests(unittest.TestCase):
    def test_fixed_scope_and_cohort_separation(self):
        d = r.build()
        self.assertEqual(len(d['rows']), 18)
        self.assertEqual(len(d['historical_diagnostics']), 10)
        self.assertEqual(d['external_suites_executed'], 0)
        self.assertFalse(d['reviewer_diagnostics_included'])
        self.assertFalse(d['qualified'])
        self.assertEqual(d['version'], '2026-11-11.3')
        self.assertTrue(all(not any('rank' in key for key in row) for row in d['rows']))

    def test_historical_identifiers_follow_the_evidence(self):
        evidence = json.loads((r.BASE/'leaderboard-data.json').read_text())
        source_ids = [m['model'] for m in evidence['historical']['models']]
        ids = [m['id'] for m in r.build()['historical_diagnostics']]
        self.assertEqual(ids, source_ids)
        self.assertEqual(len(set(ids)), 10)

    def test_complete_accounting_is_distinct_from_cost_comparability(self):
        exported = r.outputs()
        roster = json.loads(exported[r.BASE/'model-roster.json'])
        rows = {m['id']: m for m in roster['rows']}
        blocked = rows['sakana/fugu-max']
        self.assertEqual(blocked['not_incurred_calls'], 18)
        self.assertEqual(blocked['known_usd'], 0)
        self.assertTrue(blocked['accounting_complete'])
        self.assertFalse(blocked['cost_comparison_eligible'])
        self.assertIsNone(blocked['comparable_cost_usd'])
        self.assertEqual(blocked['reported_providers'], [])
        self.assertEqual(blocked['provider_identity_records'], 0)
        partial = rows['google/gemini-4-argon']
        self.assertGreater(partial['known_usd'], 0)
        self.assertEqual(partial['unknown_cost_count'], 1)
        self.assertFalse(partial['accounting_complete'])
        self.assertIsNone(partial['comparable_cost_usd'])
        self.assertEqual(partial['reported_providers'], ['Google AI Studio'])
        self.assertEqual(partial['provider_identity_records'], 17)
        complete = rows['openai/gpt-6.1-sol']
        self.assertTrue(complete['cost_comparison_eligible'])
        self.assertEqual(complete['comparable_cost_usd'], complete['known_usd'])
        self.assertEqual(sum(m['unknown_cost_count'] for m in rows.values()), 5)
        csv_rows = list(csv.DictReader(io.StringIO(exported[r.BASE/'model-roster.csv'].decode())))
        for m in csv_rows:
            self.assertEqual(json.loads(m['reported_providers']), rows[m['id']]['reported_providers'])
        self.assertEqual(sum(m['verification_complete_calls'] for m in rows.values()), 148)
        self.assertEqual(sum(m['translation_complete_calls'] for m in rows.values()), 151)
        for m in rows.values():
            self.assertEqual((m['verification_assigned_calls'], m['translation_assigned_calls']), (9, 9))
            self.assertEqual(m['verification_complete_calls'] + m['translation_complete_calls'], m['complete_calls'])

    def test_counts_coverage_and_context_from_frozen_records(self):
        d = r.build()
        self.assertEqual(sum(x['label_matches'] == x['assigned_labels'] for x in d['rows']), 6)
        self.assertEqual([r['name'] for r in d['rows']], sorted((r['name'] for r in d['rows']), key=lambda n:n.split(':',1)[-1].strip().casefold()))
        blocked = next(x for x in d['rows'] if 'fugu' in x['id'])
        self.assertIsNone(blocked['agreement_received'])
        self.assertEqual(blocked['classification_coverage'], 0)
        self.assertEqual(blocked['missing_labels'], 324)
        self.assertIsNone(blocked['observed_prompt_tokens_max'])
        gemini = next(x for x in d['rows'] if x['id'].startswith('google/'))
        self.assertEqual(gemini['agreement_received'], 1)
        self.assertEqual(gemini['missing_labels'], 36)
        self.assertLess(gemini['classification_coverage'], 1)
        for row in d['rows']:
            self.assertEqual(row['classified_labels'] + row['missing_labels'], row['assigned_labels'])
            self.assertEqual(row['label_matches'] + row['disagreements'], row['classified_labels'])
            if row['observed_prompt_tokens_max'] is not None:
                self.assertGreaterEqual(row['observed_prompt_tokens_max'], row['observed_prompt_tokens_min'])
                self.assertLess(row['observed_prompt_tokens_max'], row['advertised_context_tokens'])


if __name__ == '__main__': unittest.main()
