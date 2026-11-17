"""Release status must not count cancelled requests as a completed study."""
import json
from collections import Counter
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class QualificationConsistencyTests(unittest.TestCase):
    def test_generation_scope_matches_retained_results(self):
        roadmap = json.loads((ROOT / 'docs/qualification-roadmap.json').read_text(encoding='utf-8'))
        published = json.loads((ROOT / 'web/downloads/blueprintbench/generation-results.json').read_text(encoding='utf-8'))
        scope = roadmap['current_development_study']; result = published['analysis']['summary']
        release = json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))
        studies = release['current_studies']
        self.assertEqual(scope['release_tag'], studies['specification_generation']['tag'])
        self.assertEqual(roadmap['current_evidence_release'], scope['release_tag'])
        process = roadmap['related_studies']['process_interpretation']
        self.assertEqual(process['release_tag'], studies['process_interpretation']['tag'])
        self.assertEqual(scope['state'], 'closed_incomplete')
        self.assertEqual(scope['assigned_calls'], result['assigned_calls'])
        self.assertEqual(scope['model_configurations'], len(published['models']))
        self.assertEqual(scope['supplemental_assignments'], 0)
        self.assertEqual(scope['original_assignments'], result['assigned_calls'])
        self.assertFalse(roadmap['independently_qualified'])
        self.assertFalse(roadmap['numerical_ranks_enabled'])

    def test_review_agent_metadata_matches_retained_cases(self):
        release = json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))
        study = release['current_studies']['local_review_agent_end_to_end']
        statuses = Counter()
        for path in (ROOT / study['evidence']).glob('*/report.json'):
            report = json.loads(path.read_text(encoding='utf-8'))
            self.assertFalse(report['qualified'])
            statuses.update(item['status'] for item in report['items'])
        self.assertEqual(study['assigned_cases'], sum(statuses.values()))
        self.assertEqual(statuses, {
            'advisory_contract_valid': study['advisory_contract_valid'],
            'transport_failed': study['transport_failed'],
        })
        self.assertFalse(study['independently_validated'])

if __name__ == '__main__': unittest.main()
