"""
Offline tests for adding data: reading files, checking rows, and the endpoint. The database is replaced with a fake.

Run from the backend folder:  python3 -m unittest tests.test_importing -v
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("NEO4J_URI", "bolt://localhost:7687")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import dataset, importing  # noqa: E402
from app.services.importing import ImportProblem, parse, run_import  # noqa: E402

client = TestClient(app)
ORDER = {"salesOrder": "900001", "soldToParty": "320000083", "creationDate": "2025-08-01", "totalNetAmount": "10.5"}


class ImportCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.builder = mock.MagicMock()
        for patch in (
            mock.patch.object(dataset, "IMPORT_DIR", self.folder),
            mock.patch.object(importing, "GraphBuilder", return_value=self.builder),
            mock.patch.object(importing, "GraphAnalyticsEngine"),
            mock.patch.dict(os.environ, {"IMPORT_API_KEY": ""}),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def problems(self, rows, table=None):
        with self.assertRaises(ImportProblem) as caught:
            run_import({None: rows}, table, dry_run=True)
        return " ".join([str(caught.exception), *caught.exception.problems])


class Reading(unittest.TestCase):
    def test_json_shapes(self):
        for text in ('[{"a": 1}]', '{"a": 1}', '{"a": 1}\n', '\ufeff[{"a": 1}]'):
            with self.subTest(text):
                self.assertEqual(parse(text.encode(), "json"), {None: [{"a": 1}]})
        self.assertEqual(parse(b'{"a": 1}\n\n{"a": 2}\n', "json"), {None: [{"a": 1}, {"a": 2}]})
        self.assertEqual(parse(b'{"plants": [{"plant": "1"}]}', "json"), {"plants": [{"plant": "1"}]})

    def test_csv_separators_quotes_and_empty_cells(self):
        for text in ('a,b\n"x,1",\n', "a;b\n\"x,1\";\n", "a\tb\nx,1\t\n"):
            with self.subTest(text):
                self.assertEqual(parse(text.encode(), "csv"), {None: [{"a": "x,1"}]})

    def test_unreadable_files_are_explained(self):
        for body, kind, text in [
            (b"", "json", "empty"), (b"[]", "json", "no records"), (b"a,b\n", "csv", "no records"),
            (b"{oops", "json", "not valid JSON"), (b'{"a":1}\n{oops', "json", "Line 2"), (b"[1]", "json", "records"),
            (b'{"nope": [{}]}', "json", "Unknown table"), (b"a,b\n1\n", "csv", "header"),
            (b"a,a\n1,2\n", "csv", "same name"), (b"PK\x03\x04\xff", "csv", "UTF-8"),
        ]:
            with self.subTest(body), self.assertRaises(ImportProblem) as caught:
                parse(body, kind)
            self.assertIn(text, str(caught.exception))


class Checking(ImportCase):
    def test_every_sample_table_is_recognised_and_unchanged(self):
        for table in dataset.TABLES:
            with self.subTest(table):
                rows = [dict(r) for r in dataset.sample_rows(table)]
                summary = run_import({None: rows}, dry_run=True)["tables"][0]
                self.assertEqual((summary["table"], summary["new"], summary["updated"]), (table, 0, 0))

    def test_headers_may_be_written_differently(self):
        row = {"Sales Order": 900001, "sold_to_party": 320000083.0, "CREATIONDATE": "2025-08-01",
               "Total Net Amount": "5", "id": "evil"}
        summary = run_import({None: [row]}, dry_run=True)["tables"][0]
        self.assertEqual(summary["preview"], [{"salesOrder": "900001", "soldToParty": "320000083",
                                               "creationDate": "2025-08-01T00:00:00.000Z", "totalNetAmount": 5.0}])
        self.assertEqual(summary["ignored_columns"], ["id"])

    def test_bad_values_are_rejected(self):
        for change, text in [
            ({"totalNetAmount": "1,500"}, "plain number"), ({"totalNetAmount": "NaN"}, "plain number"),
            ({"creationDate": "31/12/2025"}, "not a date"), ({"salesOrder": "9.4E+09"}, "spreadsheet"),
            ({"transactionCurrency": "USD"}, "USD"), ({"salesOrder": ""}, "salesOrder is missing"),
            ({"soldToParty": None}, "soldToParty is missing"),
        ]:
            with self.subTest(change):
                self.assertIn(text, self.problems([{**ORDER, **change}]))

    def test_an_existing_record_can_be_updated_with_only_some_columns(self):
        summary = run_import({None: [{"salesOrder": "740506", "totalNetAmount": 1}]}, dry_run=True)["tables"][0]
        self.assertEqual((summary["new"], summary["updated"]), (0, 1))

    def test_flags_become_true_or_false(self):
        row = {"billingDocument": "90504248", "billingDocumentIsCancelled": "FALSE"}
        summary = run_import({None: [row]}, dry_run=True)["tables"][0]
        self.assertIs(summary["preview"][0]["billingDocumentIsCancelled"], False)

    def test_missing_partner_records_are_a_warning(self):
        result = run_import({None: [{**ORDER, "soldToParty": "777"}]}, dry_run=True)
        self.assertIn("777", result["warnings"][0])
        together = {"sales_order_headers": [{**ORDER, "soldToParty": "777"}],
                    "business_partners": [{"businessPartner": "777", "businessPartnerFullName": "New Ltd"}]}
        self.assertEqual(run_import(together, dry_run=True)["warnings"], [])

    def test_unclear_columns_ask_for_a_type(self):
        self.assertIn("Choose the type", self.problems([{"foo": 1}]))


class Importing(ImportCase):
    def test_dry_run_writes_nothing(self):
        run_import({None: [ORDER]}, dry_run=True)
        self.builder.load.assert_not_called()
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_rows_are_kept_and_later_ones_update_them(self):
        before = importing.revision()
        run_import({None: [ORDER]})
        run_import({None: [{"salesOrder": "900001", "totalNetAmount": 20}]})
        self.assertNotEqual(importing.revision(), before)
        saved = dataset.imported_rows("sales_order_headers")
        self.assertEqual([(r["soldToParty"], r["totalNetAmount"]) for r in saved], [("320000083", 20.0)])
        self.assertEqual(len(self.builder.load.call_args.args[0]["sales_order_headers"]), 101)
        self.assertEqual(len(dataset.load_all()["sales_order_headers"]), 101)

    def test_a_failed_load_keeps_nothing(self):
        self.builder.load.side_effect = RuntimeError("database is down")
        before = importing.revision()
        with self.assertRaises(RuntimeError):
            run_import({None: [ORDER]})
        self.assertEqual(list(self.folder.iterdir()), [])
        self.assertEqual(importing.revision(), before)


class Endpoint(ImportCase):
    def post(self, body, kind="application/json", query="", **headers):
        return client.post(f"/api/import{query}", content=body, headers={"Content-Type": kind, **headers})

    def test_import_and_errors(self):
        self.assertEqual(self.post(json.dumps(ORDER), query="?dry_run=true").json()["imported"], False)
        with mock.patch("app.api.imports.forget_records") as forget:
            self.assertEqual(self.post(json.dumps(ORDER)).json()["imported"], True)
            forget.assert_called_once()
        r = self.post(json.dumps({**ORDER, "totalNetAmount": "x"}))
        self.assertEqual(r.status_code, 422)
        self.assertIn("row 1", r.json()["detail"]["problems"][0])
        self.assertEqual(self.post("{}", query="?table=nope").status_code, 422)

    def test_content_types_that_other_websites_could_send_are_refused(self):
        for kind in ("text/plain", "multipart/form-data", ""):
            self.assertEqual(self.post(json.dumps(ORDER), kind).status_code, 415)
        self.builder.load.assert_not_called()

    def test_key_is_checked_when_set(self):
        with mock.patch.dict(os.environ, {"IMPORT_API_KEY": "secret"}):
            self.assertTrue(client.get("/api/import/tables").json()["key_required"])
            self.assertEqual(self.post(json.dumps(ORDER)).status_code, 401)
            self.assertEqual(self.post(json.dumps(ORDER), **{"X-Import-Key": "wrong"}).status_code, 401)
            self.assertEqual(self.post(json.dumps(ORDER), **{"X-Import-Key": "secret"}).status_code, 200)

    def test_size_limit(self):
        with mock.patch("app.api.imports.MAX_BYTES", 5):
            self.assertEqual(self.post(json.dumps(ORDER)).status_code, 413)


if __name__ == "__main__":
    unittest.main()
