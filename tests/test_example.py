"""An independent, generated fixture for the source-only distribution."""

import json
from pathlib import Path
from unittest import TestCase

from lab.cases import past
from secondwind.api import Workspace
from secondwind.contrasts import from_table
from secondwind.experiment import examples, simulated_packet
from secondwind.feeds import Watcher
from secondwind.journal import Journal
from secondwind.schedules import ScheduleReader, extract, mappings
from secondwind.transfer import examine
from secondwind.transits import read_source

from .support import scratch

ROOT = Path(__file__).resolve().parents[1]


class SourceTest(TestCase):
    def test_curated_seed(self):
        saved = json.loads((ROOT / "secondwind/data/notebook.json").read_text())
        expected = past() + from_table((ROOT / "examples/shunyi.trials.csv").read_text())
        self.assertEqual(saved, expected)
        self.assertTrue(all("packet" not in e and "photometry" not in e for e in saved))

    def test_local_lossless(self):
        seq = simulated_packet()
        result = examine(seq)
        self.assertTrue(result["only_joint"] and result["roundtrip"])
        self.assertTrue(examples()["rescue"]["trial"]["rescue"])
        self.assertFalse(examples()["blocked"]["trial"]["fits"])
        self.assertEqual(len(seq), 128)
        self.assertEqual(seq.count(-32768), 1)
        work = Workspace(scratch(self) / "checking.db")
        work.call(
            "/api/archive-trial", dict(name="Simulated input", budget=96, words=seq, revision=0)
        )
        before = work.book.snapshot()["ideas"][0]
        self.assertEqual(before["status"], "failed")
        for name in ("positions", "scale"):
            work.call("/api/enable", dict(key=name, revision=work.book.revision()))
            self.assertTrue(work.reader.scan())
        self.assertEqual(work.book.snapshot()["ideas"][0]["status"], "passed")
        for k in ("method.positions.v1", "method.scale.v1"):
            self.assertNotEqual(work.book.preview(k)["ideas"][0]["status"], "passed")
        self.assertFalse(work.reader.scan(True))
        work.close()

    def test_timing_flow(self):
        root = scratch(self)
        binding = root / "targets.csv"
        binding.write_text("name,target,planet\nDemo1b,Demo,Demo 1 b\n")
        header = "name,T0,P,duration_hours,ttv_flag\n"
        line = "Demo1b,2450001,1,3,0\n"
        compact = extract((header + 2 * line).encode(), "1" * 40, "2020-01-01", mappings(binding))
        path = root / "schedule.json"
        path.write_text(json.dumps(compact))
        b = Journal(root / "curves.db")
        w = Watcher(b, timings=ScheduleReader(binding, str(path)))
        self.assertFalse(w.scan())
        sample = read_source(
            dict(
                id="synthetic",
                target="Demo",
                title="Generated periodic signal",
                band="simulated",
                date="2010-01-01",
                source="Generated observations for a test",
                points=[[2450000 + i / 8, 10.04 if i % 8 == 0 else 10] for i in range(65)],
            ),
            "light",
        )
        b.add(sample)
        self.assertEqual(b.snapshot()["ideas"][0]["status"], "waiting")
        w.scan()
        self.assertFalse(w.errors)
        self.assertEqual(b.revision(), 3)
        self.assertEqual(b.all()[-1]["type"], "trial")
        self.assertFalse(w.scan(force=True))
        self.assertEqual(w.timings.status["unchanged"], 1)
        with self.assertRaises(ValueError):
            extract(
                (header + line + line.replace("1,1,3", "1,1,4")).encode(),
                "1" * 40,
                "2020-01-01",
                mappings(binding),
            )
