"""Boot the FreeRTOS image in QEMU and compare its deadlines with scheduling.py."""

import argparse
import csv
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from scheduling import Task, rm_response_times, simulate, utilization

BUILD = ROOT / "build"
SAVED = ROOT / "results"
IMAGE = BUILD / "scheduler.elf"
TIMER_PER_US = 25
TIMER_PER_MS = 1000 * TIMER_PER_US
DISPATCHER = 3
IDLE = 4
REPEATS = 3

# Each pair is (cost, period). The period order also resolves deadline ties.
CASES = {
    "light": [(2, 5), (3, 7)],
    "baseline": [(2, 5), (4, 7)],
    "paper": [(1, 3), (1, 4), (2, 5)],
    "harmonic": [(2, 4), (4, 8)],
    "overload": [(2, 5), (5, 7)],
}


@dataclass(frozen=True)
class Scenario:
    case: str
    policy: str
    unit_us: int

    @property
    def tasks(self):
        return CASES[self.case]

    @property
    def horizon(self):
        return math.lcm(*(period for cost, period in self.tasks))

    @property
    def fixed(self):
        return {"RM": len(self.tasks), "MIXED": 1, "EDF": 0}[self.policy]

    @property
    def name(self):
        return f"{self.case}-{self.policy}-{self.unit_us}"


def predict(scenario):
    """Preserve exact scaled costs in the zero-overhead Python scheduler."""
    quantum = math.gcd(1000, scenario.unit_us)
    scale = 1000 // quantum
    tasks = [Task(chr(65 + i), cost * scenario.unit_us // quantum, period * scale)
             for i, (cost, period) in enumerate(scenario.tasks)]
    intervals, misses = simulate(tasks, scenario.policy, scenario.horizon * scale,
                                 fixed_count=scenario.fixed)
    if scenario.policy == "RM":
        feasible = all(r is not None for r in rm_response_times(tasks).values())
        if feasible != (not misses):
            raise ValueError("RM response analysis disagrees with the replay")
    if scenario.policy == "EDF" and (utilization(tasks) <= 1) != (not misses):
        raise ValueError("EDF utilization test disagrees with the replay")
    midpoints = []
    for tick in range(scenario.horizon):
        sample = tick * scale + scale // 2
        label = next(job[0] for start, end, job in intervals if start <= sample < end)
        midpoints.append("-" if label == "idle" else label)
    return (misses[0][0] // scale if misses else None), utilization(tasks), midpoints


def boot(scenario):
    # shift=3 assigns 8 virtual ns per instruction. Each loop costs 2 instructions.
    iterations, residue = divmod(scenario.unit_us * 1000, 2 * 8)
    if residue:
        raise ValueError("Choose a workload representable by whole loop iterations")
    values = [scenario.fixed, scenario.horizon, iterations]
    for cost, period in scenario.tasks:
        values.extend([cost, period])
    argument = ":".join(map(str, values))
    command = [
        "qemu-system-arm", "-M", "mps2-an385", "-display", "none",
        "-serial", "none", "-monitor", "none", "-nic", "none",
        "-icount", "shift=3,align=off,sleep=off", "-kernel", str(IMAGE),
        "-semihosting-config", f"enable=on,target=native,arg={argument}",
    ]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=15, text=True)
    if result.returncode:
        raise RuntimeError(f"{scenario.name} failed\n{result.stdout}")
    lines = [line for line in result.stdout.splitlines()
             if not line.startswith("qemu-system-arm: warning: nic lan9118.0 has no peer")]
    if not lines or not lines[-1].startswith("END,"):
        raise ValueError(f"Missing terminal record for {scenario.name}")
    return lines


def decode(scenario, lines):
    records = {"J": [], "T": [], "S": [], "END": []}
    for line in lines:
        kind, *values = line.split(",")
        records[kind].append(tuple(map(int, values)))
    (stop, boundary), = records["END"]
    ticks, switches, jobs = records["T"], records["S"], records["J"]
    if not 0 < stop <= scenario.horizon or len(ticks) != stop:
        raise ValueError("Missing clock boundaries")
    for expected, (tick, wake, end) in enumerate(ticks + [(stop, boundary, boundary)]):
        if tick != expected or not tick*TIMER_PER_MS <= wake <= end < (tick+1)*TIMER_PER_MS:
            raise ValueError(f"Bad timer record at tick {expected}")
    if sum(task == DISPATCHER for time, task in switches) != stop + 1:
        raise ValueError("Dispatcher was not selected once per clock boundary")
    if any(index not in (IDLE, DISPATCHER) and not 0 <= index < len(scenario.tasks)
           for time, index in switches):
        raise ValueError("Unexpected switch target")
    if switches[-1][0] > boundary or any(a[0] >= b[0] for a, b in zip(switches, switches[1:])):
        raise ValueError("Unordered switch events")
    expected_jobs = [(i, t, t + period) for t in range(stop)
                     for i, (_, period) in enumerate(scenario.tasks) if t % period == 0]
    if [row[:3] for row in jobs] != expected_jobs:
        raise ValueError("Job releases disagree with the periodic task definitions")
    return stop, boundary, ticks, switches, jobs


def microseconds(counts):
    return round(counts / TIMER_PER_US, 2)


def analyze(scenario, lines):
    stop, boundary, ticks, switches, jobs = decode(scenario, lines)
    predicted, load, reference = predict(scenario)
    missed = []
    details = []
    for task, release, deadline, start, finish in jobs:
        if ((start and not release*TIMER_PER_MS <= start <= boundary)
                or (finish and not 0 < start < finish <= boundary)):
            raise ValueError("Inconsistent job timestamps")
        late = deadline <= stop and (not finish or finish > deadline*TIMER_PER_MS)
        if late:
            missed.append(deadline)
        status = "done" if finish else "pending"
        if late:
            status = "late"
        details.append({
            "run": scenario.name, "task": chr(65 + task), "release_ms": release,
            "deadline_ms": deadline, "status": status,
            "start_us": microseconds(start) if start else None,
            "finish_us": microseconds(finish) if finish else None,
            "response_us": microseconds(finish-release*TIMER_PER_MS) if finish else None,
            "slack_us": microseconds(deadline*TIMER_PER_MS-finish) if finish else None,
        })
    first = min(missed, default=None)
    if (first or scenario.horizon) != stop:
        raise ValueError("Firmware stopped at the wrong deadline")

    # Sample midway through each millisecond, away from the SysTick interrupt.
    midpoints = []
    for tick in range(stop):
        mid = tick*TIMER_PER_MS + TIMER_PER_MS//2
        task = next(task for time, task in reversed(switches) if time <= mid)
        midpoints.append({DISPATCHER: "D", IDLE: "-"}.get(task, chr(65 + task)))
    offsets = [wake - tick*TIMER_PER_MS for tick, wake, end in ticks]
    common = min(stop, predicted or stop)
    matches = sum(a == b for a, b in zip(midpoints[:common], reference[:common]))
    summary = {
        "run": scenario.name, "load": str(load), "horizon_ms": scenario.horizon,
        "model_miss_ms": predicted, "rtos_miss_ms": first, "observed_ms": stop,
        "max_dispatch_us": microseconds(max(end - wake for tick, wake, end in ticks)),
        "wake_jitter_us": microseconds(max(offsets) - min(offsets)),
        "samples_compared": common, "samples_matched": matches,
        "rtos_midpoints": "".join(midpoints), "model_midpoints": "".join(reference[:common]),
    }
    return summary, details


def save_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def scenarios():
    for name in CASES:
        policies = ["RM", "MIXED", "EDF"] if name == "paper" else ["RM", "EDF"]
        for policy in policies:
            for unit in [980, 1000]:
                yield Scenario(name, policy, unit)
    # Probe the sensitivity of the paper's mixed policy near its limit.
    for unit in range(982, 1000, 2):
        yield Scenario("paper", "MIXED", unit)


def read_traces(path):
    traces = {}
    name = None
    for line in path.read_text().splitlines():
        if line.startswith("RUN,"):
            name = line.split(",", 1)[1]
            if name in traces:
                raise ValueError(f"Duplicate run {name}")
            traces[name] = []
        elif name is None:
            raise ValueError("Expected a RUN header")
        else:
            traces[name].append(line)
    return traces


def repeated_boot(scenario):
    lines = boot(scenario)
    for _ in range(REPEATS - 1):
        if boot(scenario) != lines:
            raise RuntimeError(f"{scenario.name} gave inconsistent timing on repeated boots")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true",
                        help="analyze saved firmware records without launching QEMU")
    replay = parser.parse_args().replay
    traces = read_traces(SAVED / "traces.txt") if replay else {}
    if replay and set(traces) != {s.name for s in scenarios()}:
        raise ValueError("Saved runs do not match the experiment scenarios")
    summaries, jobs = [], []
    print("Run                   Ideal miss   RTOS miss   Sampled workers")
    for scenario in scenarios():
        if not replay:
            traces[scenario.name] = repeated_boot(scenario)
        lines = traces[scenario.name]
        summary, details = analyze(scenario, lines)
        summaries.append(summary)
        jobs.extend(details)
        print(f"{scenario.name:21} {str(summary['model_miss_ms']):12}"
              f" {str(summary['rtos_miss_ms']):11} {summary['rtos_midpoints'][:20]}")
    results = BUILD / ("replay" if replay else "results")
    results.mkdir(parents=True, exist_ok=True)
    save_csv(results / "runs.csv", summaries)
    save_csv(results / "jobs.csv", jobs)
    if replay:
        for filename in ("runs.csv", "jobs.csv"):
            if (results / filename).read_text() != (SAVED / filename).read_text():
                raise ValueError(f"Replay differs from the saved {filename}")
        print(f"Replayed {len(summaries)} traces without QEMU. Both CSVs match the saved results.")
    else:
        with (results / "traces.txt").open("w") as stream:
            for name, lines in traces.items():
                stream.write(f"RUN,{name}\n" + "\n".join(lines) + "\n")
        print(f"{len(summaries)} scenarios × {REPEATS} boots, all repeated traces identical.")


if __name__ == "__main__":
    main()
