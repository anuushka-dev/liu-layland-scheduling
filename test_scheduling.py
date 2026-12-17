import unittest

from scheduling import Task, bound_example, rm_bound, rm_response_times, simulate, utilization


class SchedulingTests(unittest.TestCase):
    def test_mixed_sorts_by_period_and_uses_edf_below_fixed_group(self):
        tasks = [Task("C", 2, 5), Task("A", 1, 3), Task("B", 1, 4)]
        trace, misses = simulate(tasks, "MIXED", 60, fixed_count=1)
        self.assertEqual(trace[3:5], [(3, 4, ("A", 3)), (4, 5, ("C", 0))])
        self.assertEqual(misses, [])
        for count, policy in [(0, "EDF"), (3, "RM")]:
            self.assertEqual(simulate(tasks, "MIXED", 60, fixed_count=count),
                             simulate(tasks, policy, 60))
        with self.assertRaises(ValueError):
            simulate(tasks, "MIXED", 60, fixed_count=4)
        with self.assertRaises(ValueError):
            simulate(tasks, "RMM", 60)

    def test_rm_miss_and_edf_success(self):
        tasks = [Task("T1", 2, 5), Task("T2", 4, 7)]
        self.assertEqual(rm_response_times(tasks), {"T1": 2, "T2": None})
        self.assertEqual(simulate(tasks, "RM", 7)[1], [(7, "T2", 0)])
        self.assertEqual(simulate(tasks, "EDF", 35)[1], [])

    def test_above_rm_bound_can_still_pass(self):
        tasks = [Task("T1", 2, 5), Task("T2", 3, 7)]
        self.assertGreater(utilization(tasks), rm_bound(2))
        self.assertEqual(rm_response_times(tasks), {"T1": 2, "T2": 5})
        self.assertEqual(simulate(tasks, "RM", 35)[1], [])

    def test_edf_accepts_completion_at_deadline_and_detects_overload(self):
        self.assertEqual(simulate([Task("T1", 2, 2)], "EDF", 2)[1], [])
        self.assertEqual(simulate([Task("T1", 3, 2)], "EDF", 2)[1], [(2, "T1", 0)])

    def test_near_tight_rm_bound(self):
        for count in (2, 3, 5, 10, 20, 50):
            with self.subTest(count=count):
                tasks = bound_example(count)
                self.assertAlmostEqual(float(utilization(tasks)), rm_bound(count), places=5)
                self.assertTrue(all(r is not None for r in rm_response_times(tasks).values()))
                last = tasks[-1]
                tasks[-1] = Task(last.name, last.execution + 1, last.period)
                self.assertIsNone(rm_response_times(tasks)[last.name])
                self.assertLessEqual(utilization(tasks), 1)


if __name__ == "__main__":
    unittest.main()
