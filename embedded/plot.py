"""Plot switch timestamps and first-job completion margins from make run."""
import argparse
import csv

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from experiment import BUILD, DISPATCHER, IDLE, SAVED, TIMER_PER_MS, read_traces

INK = "#162f48"
DANGER = "#ac372d"
COLORS = ["#08796e", "#435faa", "#9b5b16", "#b7c7d3", "#eef2f4"]


def first_window(ax, rows, traces):
    labels = ["RM", "Mixed", "EDF"]
    for y, label in enumerate(labels):
        name = f"paper-{label.upper()}-1000"
        events = [(int(t) / TIMER_PER_MS, int(worker))
                  for tag, t, worker in csv.reader(line for line in traces[name] if line.startswith("S,"))]
        for (start, worker), (end, _) in zip(events, events[1:]):
            width = min(end, 5) - start
            if width <= 0:
                break
            ax.barh(y, width, left=start, height=0.63, color=COLORS[worker])
            if worker not in (IDLE, DISPATCHER) and width > 0.35:
                ax.text(start + width/2, y, chr(65 + worker), ha="center",
                        va="center", weight="bold", color="white")
        job = rows[name]
        passed = job["status"] == "done"
        text = f"C finished at {float(job['finish_us'])/1000:.3f} ms" if passed else "C missed at 5 ms"
        ax.text(5.12, y, text, va="center", weight="bold", color=COLORS[0] if passed else DANGER)
    ax.axvline(5, color=DANGER, lw=1.6)
    ax.set(yticks=range(3), yticklabels=labels, xticks=range(6), xlim=(0, 6.95),
           ylim=(2.5, -0.5), xlabel="Virtual time since release (ms)")
    ax.set_title("Which worker runs before C’s first deadline?  ·  1,000 µs per unit", loc="left", pad=13)
    ax.tick_params(length=0, pad=6)
    ax.spines[:].set_visible(False)


def margin(ax, rows):
    points = sorted((int(name.split("-")[-1]), job["slack_us"])
                    for name, job in rows.items() if name.startswith("paper-MIXED-"))
    budgets = [unit for unit, slack in points]
    completed = [(unit, float(slack)) for unit, slack in points if slack]
    # A runs twice, B once and C needs two work units by 5 ms.
    ax.plot(budgets, [5000 - 5*u for u in budgets], "--", color=COLORS[1],
            lw=2, label="Ideal model")
    if completed:
        x, y = zip(*completed)
        ax.plot(x, y, marker="o", lw=2.3, color=COLORS[0], label="FreeRTOS completion")
        ax.annotate(f"{y[-1]:.2f} µs", xy=completed[-1], xytext=(-17, 13),
                    textcoords="offset points", color=COLORS[0], weight="bold")
    for unit, slack in points:
        if not slack:
            ax.axvspan(unit - 1, unit + 1, color="#fcebe7", lw=0, zorder=-2)
    handles, _ = ax.get_legend_handles_labels()
    handles.append(Patch(facecolor="#fcebe7", edgecolor=DANGER, label="C missed in FreeRTOS"))
    ax.legend(handles=handles, frameon=False, loc="upper right")
    ax.axhline(0, color=INK, lw=0.8)
    ax.set(xticks=budgets, xlim=(979, 1001), ylim=(-5, 110),
           ylabel="Time left at completion (µs)", xlabel="Nominal loop time per work unit (virtual µs)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Mixed policy  ·  How much time is left before 5 ms?", loc="left", pad=12)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="plot the replayed measurements")
    replay = parser.parse_args().replay
    results = BUILD / ("replay" if replay else "results")
    traces = read_traces((SAVED if replay else results) / "traces.txt")
    with (results / "jobs.csv").open() as jobs:
        first_c = {row["run"]: row for row in csv.DictReader(jobs)
                   if row["task"] == "C" and row["release_ms"] == "0"}
    plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": INK,
                         "axes.titleweight": "bold", "axes.titlecolor": INK,
                         "xtick.color": INK, "ytick.color": INK})
    fig, (top, bottom) = plt.subplots(2, figsize=(10.5, 7.5), height_ratios=[1, 1.25])
    fig.subplots_adjust(left=0.1, right=0.97, hspace=0.58, top=0.87, bottom=0.11)
    fig.text(0.04, 0.96, "LIU & LAYLAND    /    THREE TASKS       •       CORTEX-M3    /    QEMU VIRTUAL TIME",
             color="#435faa", weight="bold", fontsize=10)
    first_window(top, first_c, traces)
    margin(bottom, first_c)
    fig.savefig(results / "timing.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
