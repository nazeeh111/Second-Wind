import unittest

from secondwind.discovery import possible_requirements, quantities
from secondwind.journal import inspect

from .test_memory import N, X, goal, proof, withdraw


class DiscoveryTest(unittest.TestCase):
    def test_authoring_suggestions(self):
        text = "Latency must be at most 3 ms and power <= 2.5 W"
        self.assertEqual(
            [(m["metric"], m["op"], m["value"]) for m in possible_requirements(text)],
            [("latency", "<=", 3), ("power", "<=", 2.5)],
        )
        self.assertEqual(possible_requirements("A delay of 5 ms was observed"), [])
        self.assertEqual(quantities("A reading of 20 ± 10 ms"), [])
        self.assertEqual(quantities("A speed of 12 m/s"), [])
        self.assertEqual(quantities("The interval spans 3–4 ns")[0]["value"], [3, 4])

    def test_mention_is_never_proof(self):
        a = dict(proof("t"), text="We observed a full path latency of 800 us.")
        b = dict(proof("u"), text="The full path response time target of 0.5 ms was not reached.")
        c = dict(proof("v"), text="The full path latency was 50 ms.")
        result = inspect([goal(N), a, b, c])[0]
        self.assertEqual(result["status"], "waiting")
        rows = {m["id"]: m for m in result["mentions"]}
        self.assertEqual(set(rows), {"t", "u"})
        self.assertTrue(rows["u"]["mentions"][0]["cautioned"])
        self.assertFalse(rows["t"]["mentions"][0]["cautioned"])
        self.assertEqual(inspect([goal(N), a, proof("w", X)])[0]["status"], "testable")

    def test_zero_overlap_analogy_hits_second_channel_only(self):
        q = dict(
            goal(),
            title="Satellite",
            field="Air quality",
            observation="Raw readings exceed the downlink byte budget.",
            cause="Sensor packets overflow.",
        )
        p = dict(
            proof("audio"),
            field="Audio",
            title="Waveforms",
            text="Reversible delta filter with Rice code and predictive residual coding for lossless audio.",
        )
        result = inspect([q, p])[0]
        self.assertFalse(result["leads"])
        self.assertEqual(result["analogies"][0]["id"], "audio")
        self.assertEqual(result["analogies"][0]["terms"], [])
        self.assertEqual(result["status"], "noted")
        self.assertEqual(inspect([q, p, withdraw("off", "audio")])[0]["analogies"], [])


if __name__ == "__main__":
    unittest.main()
