import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from csv_preflight import inspect_csv, load_schema, main, SchemaError


SCHEMA = {"required": ["id", "name"], "nonblank": ["id", "name"],
          "unique": ["id"], "allow_extra": False}


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "input.csv"
        self.schema = Path(self.temp.name) / "rules.json"
        self.schema.write_text(json.dumps(SCHEMA), encoding="utf-8")

    def check(self, value, **kwargs):
        self.path.write_text(value, encoding="utf-8")
        return inspect_csv(self.path, SCHEMA, **kwargs)

    def codes(self, text):
        return [i["code"] for i in self.check(text)["issues"]]

    def test_valid_reordered(self):
        self.assertTrue(self.check("name,id\nWidget,A\nBracket,B\n")["ok"])

    def test_quoted_comma_and_multiline(self):
        r = self.check('id,name\nA,"widget, big"\nB,"two\nlines"\n')
        self.assertTrue(r["ok"])
        self.assertEqual(r["rows_checked"], 2)

    def test_utf8_bom(self):
        self.assertTrue(self.check("\ufeffid,name\nA,Éclair\n")["ok"])

    def test_invalid_width(self):
        self.assertIn("row_width", self.codes("id,name\nA\n"))

    def test_duplicate_header(self):
        self.assertIn("duplicate_header", self.codes("id, id\nA,B\n"))

    def test_missing_and_extra(self):
        self.assertEqual(self.codes("id,other\nA,B\n"), ["missing_column", "extra_column"])

    def test_blank_and_duplicate(self):
        r = self.check("id,name\nSECRET1,Widget\nSECRET1, \n")
        self.assertEqual(r["issue_count"], 2)
        self.assertNotIn("SECRET1", json.dumps(r))

    def test_empty_file(self):
        self.assertEqual(self.codes(""), ["missing_header"])

    def test_malformed_quote(self):
        self.assertIn("parse_error", self.codes('id,name\nA,"unterminated\n'))

    def test_issue_limit(self):
        r = self.check("id,name\nA,\nA,\n", limit=1)
        self.assertTrue(r["truncated"])
        self.assertEqual(r["issue_count"], 3)

    def test_custom_delimiter(self):
        self.assertTrue(self.check("id;name\nA;Widget\n", delimiter=";")["ok"])

    def test_schema_rejects_unknown_keys(self):
        self.schema.write_text('{"wat":1}')
        with self.assertRaises(SchemaError):
            load_schema(self.schema)

    def test_schema_rejects_invalid_unique(self):
        self.schema.write_text('{"required":["id"],"unique":["name"]}')
        with self.assertRaises(SchemaError):
            load_schema(self.schema)

    def test_schema_rejects_duplicates(self):
        self.schema.write_text('{"required":["id","id"]}')
        with self.assertRaises(SchemaError):
            load_schema(self.schema)

    def test_cli_json_and_exit(self):
        self.path.write_text("id,name\nA,Widget\nA,Duplicate\n")
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            status = main([str(self.path), "--schema", str(self.schema), "--json"])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(stream.getvalue())["issue_count"], 1)

    def test_cli_read_failure(self):
        with contextlib.redirect_stdout(io.StringIO()):
            status = main([str(self.path), "--schema", str(self.schema), "--json"])
        self.assertEqual(status, 2)


if __name__ == "__main__":
    unittest.main()
