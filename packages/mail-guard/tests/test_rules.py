import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'host'))
from rules import review_rules, normalize_draft


class RulesTest(unittest.TestCase):
    def test_fixtures(self):
        fixtures = json.loads((Path(__file__).parent / 'fixtures/rules.json').read_text())
        self.assertEqual(len(fixtures), 14)
        for fixture in fixtures:
            with self.subTest(fixture=fixture['name']):
                hits = review_rules(fixture['draft'])
                self.assertEqual(fixture['hit'], fixture['rule'] in [f['rule'] for f in hits])
                for flag in hits:
                    self.assertEqual(set(flag), {'rule', 'message', 'excerpt'})
                    self.assertLessEqual(len(flag['excerpt']), 120)

    def test_config_disables_and_extends(self):
        fixtures = json.loads((Path(__file__).parent / 'fixtures/rules.json').read_text())
        for fixture in fixtures:
            if fixture['hit']:
                self.assertNotIn(fixture['rule'], [f['rule'] for f in review_rules(
                    fixture['draft'], {fixture['rule']: {'enabled': False}})])
        for rule, text, field, phrase in [
            ('ai-preamble', 'Custom opening\nHi Alex,', 'phrases', 'Custom opening'),
            ('missing-attachment', 'See the bundled file.', 'phrases', 'bundled'),
            ('placeholder', 'Replace FILLME please.', 'phrases', 'FILLME'),
        ]:
            draft = {'text': text}
            self.assertNotIn(rule, [f['rule'] for f in review_rules(draft)])
            config = {rule: {field: [phrase]}}
            self.assertIn(rule, [f['rule'] for f in review_rules(draft, config)])
            config[rule]['enabled'] = False
            self.assertNotIn(rule, [f['rule'] for f in review_rules(draft, config)])

    def test_quotes_ignored_and_accents_folded(self):
        draft = {'text': 'Hello team,\n> Attached TODO **old**', 'html':
                 '<div>Hello team,</div><div class="gmail_quote"><div>Attached TODO **old**</div></div>'}
        self.assertEqual(review_rules(draft), [])
        self.assertNotIn('old', normalize_draft(draft)['text'])
        self.assertEqual(review_rules({'text': 'Hello team,\n> Attached TODO **old**'}), [])
        self.assertIn('greeting-mismatch', [f['rule'] for f in review_rules({
            'text': 'Buenos días Béa,', 'to': [{'name': 'Alex Reed', 'email': 'alex@example.com'}]})])
        self.assertNotIn('greeting-mismatch', [f['rule'] for f in review_rules({
            'text': 'Hola Álex,', 'to': [{'name': 'Alex Reed', 'email': 'alex@example.com'}]})])

    def test_greeting_generic_or_no_recipients(self):
        for greeting in ['Hi team,', 'Hello everyone,', 'Dear all,', 'Hi Alex,']:
            self.assertNotIn('greeting-mismatch', [f['rule'] for f in review_rules({'text': greeting})])

    def test_signature_blocks(self):
        self.assertIn('duplicate-signature', [f['rule'] for f in review_rules({
            'html': '<div>Hi team,</div><div class="gmail_signature">Alex Reed</div>'
                    '<div class="gmail_signature">Alex Reed</div>'})])

    def test_rule_variants(self):
        excerpt = review_rules({'text': 'Subject: ' + '😀' * 120})[0]['excerpt']
        self.assertEqual(len(excerpt), 120)
        self.assertTrue(excerpt.endswith('😀'))
        for text in ['Asunto: Update', 'Update']:
            self.assertIn('subject-in-body', [f['rule'] for f in review_rules({'subject': 'Update', 'text': text})])
        for text in ['__bold__', '# Heading', '```', '[link](https://example.com)']:
            self.assertIn('unrendered-markdown', [f['rule'] for f in review_rules({'text': text})])
        for text in ['{{first_name}}', '<insert name>', 'TODO', 'TBD', 'XXX']:
            self.assertIn('placeholder', [f['rule'] for f in review_rules({'text': text})])
        self.assertNotIn('placeholder', [f['rule'] for f in review_rules({'text': 'TODOS and XXXL are words.'})])
        self.assertNotIn('greeting-mismatch', [f['rule'] for f in review_rules({
            'text': 'Dear Bea Vale,', 'cc': [{'name': 'Bea Vale', 'email': 'bea@example.com'}]})])


if __name__ == '__main__':
    unittest.main()
