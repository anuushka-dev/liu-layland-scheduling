"""Reproduce core Liu–Layland scheduling results with integer-time tasks."""

import argparse
from dataclasses import dataclass
from fractions import Fraction
from math import lcm


@dataclass(frozen=True)
class Task:
    name: str
    execution: int
    period: int

    def __post_init__(self):
        if self.execution <= 0 or self.period <= 0:
            raise ValueError("Execution time and period must be positive integers")


@dataclass
class Job:
    task: Task
    release: int
    remaining: int

    @property
    def deadline(self):
        return self.release + self.task.period


def utilization(tasks):
    return sum((Fraction(task.execution, task.period) for task in tasks), Fraction())


def rm_bound(count):
    return count * (2 ** (1 / count) - 1)


def rm_response_times(tasks):
    """Compute worst-case response times by fixed-priority iteration."""
    ordered = sorted(tasks, key=lambda task: (task.period, task.name))
    results = {}
    for index, task in enumerate(ordered):
        higher_priority = ordered[:index]
        response = task.execution
        while response <= task.period:
            workload = task.execution + sum(
                ((response + higher.period - 1) // higher.period) * higher.execution
                for higher in higher_priority
            )
            if workload == response:
                break
            response = workload
        results[task.name] = response if response <= task.period else None
    return results


def simulate(tasks, policy, until, *, fixed_count=1):
    """Return intervals and misses, with the shortest k periods fixed for MIXED."""
    if policy == "RM":
        fixed = set(tasks)
    elif policy == "EDF":
        fixed = set()
    elif policy == "MIXED" and isinstance(fixed_count, int) and 0 <= fixed_count <= len(tasks):
        ordered = sorted(tasks, key=lambda task: (task.period, task.name))
        fixed = set(ordered[:fixed_count])
    else:
        raise ValueError("Use RM, EDF or MIXED with a valid fixed task count")

    def priority(job):
        if job.task in fixed:
            return (0, job.task.period, job.task.name)
        return (1, job.deadline, job.task.name)

    ready = []
    intervals = []
    misses = []
    for tick in range(until + 1):
        for job in ready:
            if job.deadline == tick:
                misses.append((tick, job.task.name, job.release))
        ready = [job for job in ready if job.deadline > tick]
        if tick == until:
            break
        for task in tasks:
            if tick % task.period == 0:
                ready.append(Job(task, tick, task.execution))
        if ready:
            job = min(ready, key=priority)
            label = (job.task.name, job.release)
            job.remaining -= 1
            if job.remaining == 0:
                ready.remove(job)
        else:
            label = ("idle", None)
        if intervals and intervals[-1][2] == label:
            start, _, _ = intervals[-1]
            intervals[-1] = (start, tick + 1, label)
        else:
            intervals.append((tick, tick + 1, label))
    return intervals, misses


def bound_example(count, scale=100_000):
    """Use rounded geometric periods to approach the worst-case RM bound."""
    periods = [round(scale * 2 ** (index / count)) for index in range(count)]
    next_periods = periods[1:] + [2 * scale]
    return [
        Task(f"T{index}", following - period, period)
        for index, (period, following) in enumerate(zip(periods, next_periods), 1)
    ]


def print_bound_experiment():
    print("tasks    RM bound    construction    RM at construction / after adding one tick    EDF after")
    for count in (2, 3, 5, 10, 20, 50):
        tasks = bound_example(count)
        last = tasks[-1]
        heavier = tasks[:-1] + [Task(last.name, last.execution + 1, last.period)]
        at_bound = all(value is not None for value in rm_response_times(tasks).values())
        above = all(value is not None for value in rm_response_times(heavier).values())
        edf = utilization(heavier) <= 1
        print(
            f"{count:>5}    {rm_bound(count):>8.6f}    {float(utilization(tasks)):>12.6f}"
            f"    {verdict(at_bound):>5} / {verdict(above):<5}    {verdict(edf)}"
        )


def verdict(schedulable):
    return "pass" if schedulable else "fail"


def parse_task(specification):
    try:
        execution, period = map(int, specification.split("/"))
        if min(execution, period) <= 0:
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError("use positive integers in C/T form, e.g. 2/5") from None
    return execution, period


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    compare = subcommands.add_parser("compare", help="analyze and simulate RM and EDF")
    compare.add_argument("--task", action="append", type=parse_task, metavar="C/T")
    compare.add_argument("--until", type=int, metavar="TICK", help="simulation horizon")
    compare.add_argument("--mixed", type=int, metavar="K",
                         help="also fix the K shortest periods above an EDF group")
    subcommands.add_parser("bound", help="reproduce the near-tight RM utilization bound")
    args = parser.parse_args()

    if args.command == "bound":
        print_bound_experiment()
        return

    task_specs = args.task or [(2, 5), (4, 7)]
    tasks = [Task(f"T{index}", *spec) for index, spec in enumerate(task_specs, 1)]
    if args.mixed is not None and not 0 <= args.mixed <= len(tasks):
        parser.error("--mixed must be between zero and the task count")
    until = args.until
    if until is None:
        until = lcm(*(task.period for task in tasks))
        if until > 100_000:
            parser.error("hyperperiod exceeds 100000 ticks. Set --until to choose a horizon")
    if until <= 0:
        parser.error("--until must be positive")

    used = utilization(tasks)
    responses = rm_response_times(tasks)
    print("Tasks (execution/period)", ", ".join(f"{task.name}={task.execution}/{task.period}" for task in tasks))
    print(f"Utilization {used} ({float(used):.6f})")
    print(f"RM sufficient bound {rm_bound(len(tasks)):.6f}")
    print("RM worst-case response times", ", ".join(
        f"{name}={response if response is not None else 'exceeds deadline'}"
        for name, response in responses.items()
    ))
    print(f"EDF utilization test {verdict(used <= 1)}")
    policies = ["RM", "EDF"]
    if args.mixed is not None:
        policies.append("MIXED")
    for policy in policies:
        intervals, misses = simulate(tasks, policy, until, fixed_count=args.mixed)
        print(f"\n{policy} schedule through tick {until}")
        for start, end, (name, release) in intervals:
            job = name if release is None else f"{name} released at {release}"
            print(f"  [{start:>5}, {end:>5})  {job}")
        print(f"  Deadline misses: {len(misses)}")
        for tick, name, release in misses:
            print(f"  tick {tick}: {name} released at {release}")


if __name__ == "__main__":
    main()
