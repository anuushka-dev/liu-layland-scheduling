# When does task C miss its deadline?

The [Liu and Layland paper](https://doi.org/10.1145/321738.321743) asks when one processor can finish every periodic job on time. This embedded systems lab takes their [three-task example, pp. 58–60](https://www.cs.ru.nl/~hooman/DES/liu-layland.pdf#page=13) from a hand calculation to compiled C running under **FreeRTOS on QEMU's emulated Cortex-M3**.

At the original workload, earliest-deadline-first (EDF) completed **47 of 47 jobs** in 60 virtual milliseconds. With the mixed policy, task C missed its first deadline at 5 ms. The ideal schedule gave C exactly enough time. Interrupts, scheduling, bookkeeping and tracing also use processor time in the firmware.

[Timing plot](results/timing.png) · [31 scenarios](results/runs.csv) · [507 job records](results/jobs.csv) · [Raw timer records](results/traces.txt)

![The three policies diverge at 3 and 4 ms. EDF finishes C at 4.048 ms. The mixed policy meets the deadline at 990 microseconds per unit and misses at 992.](results/timing.png)

The upper panel follows FreeRTOS task selections during the first 5 ms. Thin gray intervals mark the dispatcher. The lower panel varies the loop workload while keeping the periods fixed. Shading identifies the tested settings at which C missed. We stopped on the first miss, so those jobs have no observed finishing time.

## 1. Predict the first five milliseconds

A **task** defines recurring work. A **job** is one release of that task. All three tasks release at zero. A new job is due exactly one period after release. There is one processor, tasks are independent, and a higher-priority job can interrupt the running worker.

| Task | Work units per job | Period and relative deadline | First two absolute deadlines | Jobs in 60 ms |
|---|---:|---:|---:|---:|
| A | 1 | 3 ms | 3, 6 ms | 20 |
| B | 1 | 4 ms | 4, 8 ms | 15 |
| C | 2 | 5 ms | 5, 10 ms | 12 |

With one millisecond per unit, utilization is $U=1/3+1/4+2/5=59/60$, about **98.33%**. Releases repeat after the hyperperiod $H=\mathrm{lcm}(3,4,5)=60$ ms. In that time, the loops need $20+15+2(12)=59$ ms. The spare millisecond can occur too late to help the first C job.

Write the next worker at 3 ms and 4 ms before reading the last two columns. These are the ideal **zero-overhead** choices.

| Policy | [0,1) | [1,2) | [2,3) | [3,4) | [4,5) | First C job |
|---|---|---|---|---|---|---|
| Rate-monotonic (RM) | A | B | C | A | B | One unit left at 5 ms |
| Mixed, one fixed task | A | B | C | A | C | Finishes exactly at 5 ms |
| EDF | A | B | C | C | A | Finishes at 4 ms |

- **RM** ranks A above B above C because their periods increase in that order. A interrupts C at 3 ms and B wins at 4 ms. As a separate check, iterate $R_C=2+\lceil R_C/3\rceil+\lceil R_C/4\rceil$ starting at 2. The sequence $2,4,5,6$ first exceeds the deadline of 5 at 6.
- **Mixed** keeps A above the other two. At 4 ms, EDF chooses between C due at 5 and B due at 8. C wins.
- **EDF** looks at all ready jobs. At 3 ms, C is due at 5 and the new A is due at 6. C keeps the CPU. The ideal EDF utilization test passes because $U\leq1$ under these assumptions.

From the repository root, compare your prediction with [the simulator](../scheduling.py). The console labels A, B and C as T1, T2 and T3.

```sh
python3 scheduling.py compare --task 1/3 --task 1/4 --task 2/5 --mixed 1 --until 5
```

Remove `--until 5` to see the full hyperperiod. The simulator drops overdue jobs and continues. The embedded experiment stops at the first missed deadline or the hyperperiod, including its final deadline.

## 2. Account for the missing time

Let $w$ be nominal loop time in virtual microseconds per work unit. A job with cost $c$ runs a loop for $cw$ µs. Periods remain in milliseconds. The ideal comparison scales the costs too, so $U(w)=(w/1000)(59/60)$ for this case.

Under the mixed policy, C's first completion requires **two A jobs, one B job and two units of C** in the first 5 ms. Across the tested settings, the ideal margin is therefore $5000-5w$ µs. A finish at exactly 5,000 µs counts as on time.

| $w$ (µs) | Ideal margin | First C finish in FreeRTOS | Measured margin | Run outcome |
|---:|---:|---:|---:|---|
| 980 | 100 µs | 4,946.64 µs | 53.36 µs | 47 jobs on time |
| 990 | 50 µs | 4,995.52 µs | 4.48 µs | 47 jobs on time |
| 992 | 40 µs | Unfinished at 5 ms | Unknown | First miss at 5 ms |
| 1,000 | 0 µs | Unfinished at 5 ms | Unknown | First miss at 5 ms |

**Verify one measurement by hand.** Search [traces.txt](results/traces.txt) for `RUN,paper-MIXED-990`. Its line `J,2,0,5,50131,124888` gives worker 2 (C), release 0 ms, deadline 5 ms, start count 50,131 and finish count 124,888. The timer advances 25 counts per µs.

1. Divide 124,888 by 25 to get **4,995.52 µs** since the common time origin.
2. Subtract from 5,000 to get **4.48 µs** of slack.
3. Subtract the five nominal work units from the finish time. $4995.52-5(990)=45.52$ µs went to other execution, including the measurement code. This is a combined cost for this interval.
4. Increasing $w$ by 2 µs adds 10 µs of demand before the same deadline. In `paper-MIXED-992` the finish count is zero, meaning no completion was recorded before the stop. The last passing and first failing settings are two tested points. No exact threshold between them was measured.

With EDF at $w=1000$, C finished at **4,047.64 µs**, leaving **952.36 µs** before its first deadline. The smallest slack across the 47 EDF jobs was **362.68 µs**, for the C job released at 55 ms.

## 3. Reproduce the evidence with Python

If you want to work in a browser, open the [learning branch on GitHub](https://github.com/anuushka-dev/liu-layland-scheduling/tree/reverse-engineer-scheduling), choose **Code → Codespaces**, and create a codespace on that branch. Run the commands in its terminal. On your own computer, get a fresh checkout with Git instead.

```sh
git clone --branch reverse-engineer-scheduling https://github.com/anuushka-dev/liu-layland-scheduling.git
cd liu-layland-scheduling
```

If you already cloned the repository, run `git fetch origin`, `git switch reverse-engineer-scheduling` and `git pull --ff-only` in that checkout. Keep your own edits committed or stashed before changing branches.

From the repository root, run the following with Python 3.9 or later. Windows users can substitute `py -3` for `python3`.

```sh
python3 -m unittest -v
python3 embedded/experiment.py --replay
```

Replay reads the captured records, checks release times, timer ordering and deadlines, runs the ideal comparison and reconstructs the two CSVs in `embedded/build/replay/`. It checks both against the published data. The expected last line is `Replayed 31 traces without QEMU. Both CSVs match the saved results.`

With Matplotlib 3.6 or newer, `python3 embedded/plot.py --replay` also reconstructs `embedded/build/replay/timing.png`. Replay requires no board or ARM compiler. To take fresh measurements, continue to step 4.

## 4. Build the firmware and boot the emulator

On Debian 13 or a Debian 13 environment in WSL, install the tools once. The first build needs internet access to fetch the [FreeRTOS kernel](https://github.com/FreeRTOS/FreeRTOS-Kernel/tree/0adc196d4bd52a2d91102b525b0aafc1e14a2386). The [Makefile](Makefile) pins the revision and checks its SHA-256 digest before extraction.

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends make gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-dev qemu-system-arm python3 python3-matplotlib curl ca-certificates
make -C embedded
python3 embedded/plot.py
```

The run builds `embedded/build/scheduler.elf`, boots each scenario three times and compares the timer records. The console prints `None` when there was no miss in the observation window. It shows up to 20 midpoint samples per run. A successful repeatability check ends with `31 scenarios × 3 boots, all repeated traces identical.`

New data go to `embedded/build/results/`. Compare them with the published measurements using `diff -u embedded/results/runs.csv embedded/build/results/runs.csv`. The reference used **Arm GCC 14.2.1**, `-O2`, **FreeRTOS V11.2.0**, **QEMU 10.0.13**, the `mps2-an385` machine and Matplotlib 3.10.8. Changes in compiler output or emulator version may shift the timings.

## 5. Read all five workloads

Each pair is `work units / period in ms`. Each cell gives the **first missed deadline in ms**, or a pass through the horizon $H$. The ideal simulator used the corresponding scaled execution cost at each setting. Its verdict and first miss happened to coincide at 980 and 1,000 µs for every row.

| Case | Tasks | $H$ (ms) | Policy | Ideal at both settings | RTOS at 980 µs | RTOS at 1,000 µs |
|---|---|---:|---|---|---|---|
| Light | 2/5, 3/7 | 35 | RM | Pass | Pass | 7 |
| Light | 2/5, 3/7 | 35 | EDF | Pass | Pass | Pass |
| Baseline | 2/5, 4/7 | 35 | RM | 7 | 7 | 7 |
| Baseline | 2/5, 4/7 | 35 | EDF | Pass | Pass | Pass |
| Paper | 1/3, 1/4, 2/5 | 60 | RM | 5 | 5 | 5 |
| Paper | 1/3, 1/4, 2/5 | 60 | Mixed | Pass | Pass | 5 |
| Paper | 1/3, 1/4, 2/5 | 60 | EDF | Pass | Pass | Pass |
| Harmonic | 2/4, 4/8 | 8 | RM | Pass | Pass | 8 |
| Harmonic | 2/4, 4/8 | 8 | EDF | Pass | Pass | 8 |
| Overload | 2/5, 5/7 | 35 | RM | 7 | 7 | 7 |
| Overload | 2/5, 5/7 | 35 | EDF | 15 | 15 | 7 |

There are 22 settings in the two RTOS columns and nine extra settings in the mixed sweep from 982 through 998 µs. Each of the **31 scenarios** produced identical records across its three boots. The tables keep one trace per scenario. Repetition checks deterministic execution. It gives no statistical estimate of hardware variability.

At 980 µs, all 11 first-miss outcomes agreed with the ideal model and all 275 midpoint samples matched. At 1,000 µs, six of 11 first-miss outcomes agreed, even though 176 of 184 samples matched. In `paper-MIXED-1000` both sequences read `ABCAC`. A sample at 4.5 ms tells you who ran then. To decide whether C finished by 5 ms you need the job record.

## 6. Follow the implementation

| Step | Source | What to inspect |
|---|---|---|
| Define the experiment | [experiment.py](experiment.py) | `CASES` sets costs and periods. `predict` uses integer ticks of length `gcd(1000, w)` µs to avoid rounding. It cross-checks RM response times and the EDF utilization test. |
| Start the processor | [mps2.ld](mps2.ld), [platform.c](platform.c) | The vector table connects SVC, PendSV and SysTick to the FreeRTOS port. Timer 0 supplies the 25 MHz counter. |
| Configure the kernel | [FreeRTOSConfig.h](FreeRTOSConfig.h) | Static tasks, preemption, 1 kHz SysTick, tick and context-switch hooks. |
| Choose a worker | [scheduler.c](scheduler.c) | `dispatch` checks deadlines before `release_jobs`. `outranks` compares period order for the fixed group and absolute deadlines below it. Ties go to earlier task IDs. |
| Execute the work | [scheduler.c](scheduler.c) | Each worker waits for a notification, timestamps its start, executes a preemptible two-instruction loop and timestamps its finish. The dispatcher maps EDF or mixed priorities onto the standard FreeRTOS priority scheduler with `vTaskPrioritySet`. |
| Inspect the outcome | [experiment.py](experiment.py), [plot.py](plot.py) | `analyze` converts counts to time, checks for unfinished jobs and compares selected workers at millisecond midpoints. The plot uses switch timestamps for the upper panel and job records for the lower panel. |

**Timing model.** The origin is the first measured SysTick hook. QEMU runs with `-icount shift=3,align=off,sleep=off`, assigning 8 virtual ns per guest instruction. Each loop iteration executes `subs` and `bne`, so one 1,000 µs unit takes 62,500 iterations. The 25 MHz timer has 40 ns resolution. Firmware buffers events in RAM and prints them through semihosting after measurement. Capturing events still takes time.

**Limits.** QEMU instruction counting does not reproduce the cycle timing of a particular chip. This test checks scheduling, preemption and observed deadlines for these releases under a specified virtual clock. It does not establish worst-case execution time, interrupt latency or a safe workload for a physical board. A physical test would require a board-specific timer, the actual application workload and measurements under the intended interrupt and memory conditions.

### Read the data files

- [runs.csv](results/runs.csv) gives the loop utilization `load`, planned horizon and actual stop time, first misses, and worker sequences. Empty miss fields mean no observed miss. `max_dispatch_us` spans the dispatcher timestamp through the deadline check and release logic, excluding the terminal tick. It excludes the full cost of switching and interrupts. `wake_jitter_us` is the range of dispatcher wake offsets from the nominal millisecond boundaries. The worker comparison stops at the earlier endpoint. `-` means idle and `D` means dispatcher.
- [jobs.csv](results/jobs.csv) has 480 completed jobs, 16 late jobs and 11 jobs still pending with future deadlines when a run stopped. Start and finish are times relative to the origin. Response is finish minus release, including waiting and preemption. Slack is deadline minus finish. Missing timestamps mean the event was unobserved.
- [traces.txt](results/traces.txt) groups raw records by `RUN`. `T` gives tick, dispatcher wake and dispatch end. `J` gives task ID, release and deadline in ms, then start and finish counts. Zero in the last two fields denotes an unobserved event. `S` gives the selection time in timer counts and ID (0–2 for A–C, 3 for dispatcher, 4 for idle). The initial dispatcher selection is logged explicitly. `END` gives the stop tick and final dispatcher timestamp.

### Try changing one variable

Keep the published results as a reference. In [experiment.py](experiment.py), add `"trial": [(1, 3), (1, 4), (1, 5)],` inside `CASES`. Predict what removing the second unit of C will do to the RM deadline at 5 ms. Run `make -C embedded` and find `trial-RM-1000` and `trial-RM-980` in `embedded/build/results/runs.csv`. Compare C's first finish with its deadline in `embedded/build/results/jobs.csv`. Return the case list to its original form before using `--replay` again.

<details>
<summary>Check your prediction against the two extra RM runs</summary>

At 1,000 µs the utilization drops to 47/60. C starts at 2,026.04 µs. It needs a full millisecond, so it is still running when A interrupts at 3 ms. B arrives at 4 ms and also outranks C. The first C job still misses at 5 ms. At 980 µs, C starts at 1,980.60 µs and finishes at 2,966.12 µs, before A can interrupt it. The whole 60 ms run passes. These extra practice runs are separate from the 31 saved cases.

</details>

For your own cases, supply one to three tasks in increasing period order, with positive integer costs no greater than their periods and a hyperperiod of at most 120 ms. These limits match the firmware's static buffers. See the [worked notebook](../Experiments.ipynb) for further derivations and the [practice notebook](../Rebuild.ipynb) to implement the scheduler yourself.
