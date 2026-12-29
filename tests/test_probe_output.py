import json
import tempfile
import unittest
from pathlib import Path

from s5ip.models import Candidate, ProbeResult, Settings
from s5ip.output import render_csv, render_ip_list, render_json, render_subscription, write_outputs
from s5ip.probe import probe_candidate, probe_candidates, score


class FakeConnection:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class ProbeTests(unittest.TestCase):
    def test_probe_records_successes_and_attempt_count(self):
        calls = []

        def connector(address, timeout):
            calls.append((address, timeout))
            if len(calls) == 2:
                raise OSError("refused")
            return FakeConnection()

        result = probe_candidate(Candidate("1.1.1.1", "example.com"), 443, 1.0, 3, connector)
        self.assertIsNotNone(result)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(result.success_count, 2)
        spread = max(result.samples_ms) - min(result.samples_ms)
        expected = round(70.0 - result.latency_ms / 5.0 + 30.0 * (2 / 3) / (1.0 + spread / 100.0), 2)
        self.assertAlmostEqual(score(result), expected)

    def test_score_penalizes_inconsistent_latency_samples(self):
        steady = ProbeResult("1.1.1.1", "example.com", 443, (20.0, 20.0, 20.0), 3)
        jittery = ProbeResult("1.1.1.1", "example.com", 443, (1.0, 20.0, 200.0), 3)
        self.assertGreater(score(steady), score(jittery))

    def test_failed_probe_returns_none(self):
        result = probe_candidate(
            Candidate("1.1.1.1", "example.com"),
            443,
            0.1,
            2,
            lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("refused")),
        )
        self.assertIsNone(result)

    def test_probe_candidates_is_sorted_and_empty_safe(self):
        items = [
            Candidate("1.1.1.2", "example.com"),
            Candidate("1.1.1.1", "example.com"),
        ]
        results = probe_candidates(
            items,
            workers=2,
            attempts=1,
            connector=lambda *_args, **_kwargs: FakeConnection(),
        )
        self.assertEqual([item.address for item in results], ["1.1.1.1", "1.1.1.2"])
        self.assertEqual(probe_candidates([]), [])


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.results = [ProbeResult("1.1.1.1", "example.com", 443, (10.0, 20.0), 3)]

    def test_renderers_are_stable_and_machine_readable(self):
        self.assertIn("1.1.1.1", render_csv(self.results))
        self.assertIn("s5ip-001", render_subscription(self.results))
        self.assertEqual(json.loads(render_json(self.results))[0]["attempts"], 3)
        self.assertEqual(render_ip_list(self.results), "1.1.1.1\n")

    def test_ip_list_sorts_and_deduplicates(self):
        results = [
            ProbeResult("1.1.1.2", "example.com", 443, (10.0,), 1),
            ProbeResult("1.1.1.1", "example.com", 443, (10.0,), 1),
            ProbeResult("1.1.1.2", "example.net", 443, (12.0,), 1),
        ]
        self.assertEqual(render_ip_list(results), "1.1.1.1\n1.1.1.2\n")

    def test_writes_all_outputs_atomically_to_requested_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = write_outputs(Path(directory), self.results)
            self.assertEqual({path.name for path in paths}, {"results.csv", "results.json", "subscription.txt", "ip.txt"})
            self.assertTrue(all(path.is_file() for path in paths))


class SettingsTests(unittest.TestCase):
    def test_rejects_unbounded_values(self):
        for kwargs in ({"port": 0}, {"workers": 65}, {"attempts": 6}, {"max_candidates": 5001}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Settings(domains=("example.com",), **kwargs)


if __name__ == "__main__":
    unittest.main()
