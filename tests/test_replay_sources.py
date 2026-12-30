"""Exercise the public source downloader using local data and an isolated cache."""

import hashlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lab.screen_inputs import URL, get

from .support import scratch


class DownloadTests(unittest.TestCase):
    def test_cached_and_changed_content(self):
        directory = scratch(self)
        wire = io.BytesIO()
        with ZipFile(wire, "w") as z:
            z.writestr("data.csv", "id,prediction\nP1,0.375\n")
        data = wire.getvalue()
        digest = hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest()
        entry = {"size": len(data), "blob": digest, "path": "test/data.csv.zip"}
        with patch("lab.screen_inputs.urlopen", return_value=io.BytesIO(data)) as http:
            with self.assertRaisesRegex(ValueError, "Missing"):
                get(entry, directory, False)
            self.assertIn("P1,0.375", get(entry, directory, True))
            self.assertIn("P1,0.375", get(entry, directory, True))
            http.assert_called_once_with(URL + entry["path"], timeout=50)
            (directory / (digest + ".zip")).write_bytes(data[:10])
            with self.assertRaisesRegex(ValueError, "Changed"):
                get(entry, directory, True)
            self.assertEqual(http.call_count, 1)

    def test_locked_plans_and_outputs(self):
        folder = Path(__file__).resolve().parents[1]

        def read(name):
            return json.loads((folder / name).read_text())

        for file, sha in read("docs/arrival-lock.json")["files"].items():
            self.assertEqual(
                hashlib.sha256((folder / file).read_bytes()).hexdigest(), sha, file
            )
        for key, n in (("arrival", 102), ("transfer-screen", 143)):
            summary = read(f"results/{key}.json")["evaluations"]
            for regime in ("missing", "coarse"):
                report = summary[regime]["materials"]
                self.assertEqual(report["eligible"], n)
                self.assertEqual(report["rows"], 40 * n)
                self.assertEqual(sum(report["answers"].values()), n)
                self.assertTrue(
                    all(v["limit"] == 0 for v in report["policies"].values())
                )
        records = read("results/precision.json")["cases"]
        self.assertEqual(len(records), 8)
        self.assertTrue(
            all(
                r["every_single_excluded"]
                and r["frozen_interval_pass"]
                and r["frozen_complete_pass"]
                for r in records
            )
        )
        self.assertEqual(sum(r["other_pass"]["frozen"] for r in records), 4)
        for r in records:
            if r["other_pass"]["frozen"]:
                self.assertTrue(r["other_pass"][r["case"].split("/")[-1]])
