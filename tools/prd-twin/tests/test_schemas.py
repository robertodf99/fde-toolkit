import json
from pathlib import Path
import unittest

from prd_twin.core import CORE_NODE_KINDS, CORE_RELATIONS
from jsonschema import Draft202012Validator


class SchemaTests(unittest.TestCase):
    def test_schemas_are_valid_and_close_the_core_vocabulary(self):
        directory = Path(__file__).parents[1] / 'src/prd_twin/schemas'
        for path in directory.glob('*.json'):
            Draft202012Validator.check_schema(json.loads(path.read_text()))
        profile = json.loads((directory / 'profile.schema.json').read_text())
        kinds = profile['properties']['node_kinds']['additionalProperties']['properties']['core']['enum']
        relations = profile['properties']['relation_kinds']['additionalProperties']['properties']['core']['enum']
        self.assertEqual(set(kinds), set(CORE_NODE_KINDS) - {'Module', 'Requirement'})
        self.assertEqual(set(relations), set(CORE_RELATIONS))
