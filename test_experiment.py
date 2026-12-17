"""Check deadline accounting with tiny fixtures and captured Cortex-M3 records."""

import unittest

from embedded.experiment import SAVED, Scenario, analyze, read_traces


class FirmwareTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = read_traces(SAVED / "traces.txt")

    def test_completion_at_deadline_and_one_timer_count_later(self):
        scenario = Scenario("harmonic", "RM", 1000)
        for finish, miss, slack in [(200000, None, 0.0), (200001, 8, -0.04)]:
            with self.subTest(finish=finish):
                lines = [f"{line.rsplit(',', 1)[0]},{finish}" if line.startswith("J,1,0,8,") else line
                         for line in self.traces[scenario.name]]
                result, jobs = analyze(scenario, lines)
                self.assertEqual(result["rtos_miss_ms"], miss)
                self.assertEqual(jobs[1]["slack_us"], slack)

    def test_first_miss_leaves_future_deadlines_pending(self):
        scenario = Scenario("paper", "MIXED", 1000)
        result, jobs = analyze(scenario, self.traces[scenario.name])
        self.assertIsNone(result["model_miss_ms"])
        self.assertEqual(result["rtos_miss_ms"], 5)
        self.assertEqual(result["rtos_midpoints"], result["model_midpoints"])
        self.assertEqual([(j["task"], j["status"]) for j in jobs if not j["finish_us"]],
                         [("C", "late"), ("B", "pending")])

    def test_missing_periodic_release_is_rejected(self):
        scenario = Scenario("paper", "EDF", 1000)
        lines = [line for line in self.traces[scenario.name] if not line.startswith("J,0,3,6,")]
        with self.assertRaisesRegex(ValueError, "Job releases"):
            analyze(scenario, lines)


if __name__ == "__main__":
    unittest.main()
