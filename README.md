# Liu–Layland scheduling reproduction

A runnable reproduction of the core uniprocessor results from C. L. Liu and James W. Layland, [*Scheduling Algorithms for Multiprogramming in a Hard-Real-Time Environment*](https://doi.org/10.1145/321738.321743), *Journal of the ACM* 20(1), 46–61, 1973.

## Run in GitHub Codespaces

**Starter simulator** · [Open `main` in Codespaces](https://codespaces.new/anuushka-dev/liu-layland-scheduling) and choose **Create codespace**. From **Terminal → New Terminal**, run the comparison and four tests together.

```sh
bash .devcontainer/run.sh
```

Expect one RM deadline miss at tick 7 and zero EDF misses. The full lab below uses a different branch.

### Full project with notebooks and embedded lab

[**Open the full project in GitHub Codespaces**](https://codespaces.new/anuushka-dev/liu-layland-scheduling/tree/reverse-engineer-scheduling)

1. Sign in to GitHub and follow the link above. Choose the `reverse-engineer-scheduling` branch for the simulator, both notebooks and the embedded lab. The `main` branch contains the starter simulator.
2. Click **Create codespace** and wait for VS Code to open in your browser. GitHub loads the files automatically. You can skip downloading a ZIP or cloning the repository.
3. Open **☰ → Terminal → New Terminal**. In the panel below the editor, run these commands one at a time from the folder containing `scheduling.py`.

```sh
git branch --show-current
python3 scheduling.py compare
```

The first command prints the branch name. The demo should show **one RM deadline miss at tick 7** and **zero EDF misses**. That first miss is the result the demo is designed to explain.

<details>
<summary>Already in a codespace on main, or missing the notebooks?</summary>

To start a new workspace, open the [full project branch](https://github.com/anuushka-dev/liu-layland-scheduling/tree/reverse-engineer-scheduling) and choose **Code → Codespaces → Create codespace on reverse-engineer-scheduling**.

To keep your current workspace, save your work first. If `git status` shows local edits, commit or stash them before switching branches. Then run these commands in the same terminal.

```sh
git fetch origin
git switch reverse-engineer-scheduling
git pull --ff-only
```

Check that **Explorer** now shows `Rebuild.ipynb`, `Experiments.ipynb` and the `embedded` folder.

</details>

### Choose an experiment

Run any of these commands on `reverse-engineer-scheduling`. They use Python's standard library.

| Goal | Terminal command |
|---|---|
| Calculate the RM utilization bound | `python3 scheduling.py bound` |
| Compare RM, EDF and mixed scheduling for the first five ticks | `python3 scheduling.py compare --task 1/3 --task 1/4 --task 2/5 --mixed 1 --until 5` |
| Check all eight tests | `python3 -m unittest -v` |
| Recalculate the results from 31 recorded emulator runs | `python3 embedded/experiment.py --replay` |

After replay, look for `Both CSVs match the saved results.` in the terminal. Open **Explorer → embedded → build → replay** to inspect `runs.csv` and `jobs.csv`.

<details>
<summary><strong>Run the notebooks and generate the timing plot</strong></summary>

Install the **Python** and **Jupyter** extensions from Microsoft in the codespace if prompted. Create a Python environment once in the project folder.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install ipykernel 'matplotlib>=3.6'
```

Open a notebook in **Explorer**. Click **Select Kernel → Python Environments** and choose `.venv`.

- In `Experiments.ipynb`, click **Run All** to generate the calculations and graphs.
- In `Rebuild.ipynb`, fill in each `TODO` and press **Shift+Enter** to run one cell at a time. The checks stop at unfinished exercises.

To redraw the recorded timing plot, run both commands below. In a new terminal, activate the environment again with `source .venv/bin/activate` first.

```sh
python3 embedded/experiment.py --replay
python3 embedded/plot.py --replay
```

Click `embedded/build/replay/timing.png` in **Explorer** to view the graph. Keep the local `.venv` folder out of your commits.

</details>

<details>
<summary><strong>Build FreeRTOS and take fresh measurements with QEMU</strong></summary>

Use the default Linux codespace. Install the ARM compiler and emulator once, then build and run the experiment. The first build downloads the pinned FreeRTOS kernel. No physical board is needed.

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends make gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-dev qemu-system-arm curl ca-certificates
make -C embedded
```

Look for `31 scenarios × 3 boots, all repeated traces identical.` Open `embedded/build/results/runs.csv` for the new results. Compiler and emulator versions can affect virtual timings.

If you set up `.venv` above, run `source .venv/bin/activate` and then `python3 embedded/plot.py` to generate `embedded/build/results/timing.png`. The [embedded lab guide](https://github.com/anuushka-dev/liu-layland-scheduling/blob/reverse-engineer-scheduling/embedded/README.md) explains the measurements.

</details>

**When you finish**, save your files. Go to [Your codespaces](https://github.com/codespaces), open the **…** menu beside this workspace and choose **Stop codespace** to stop compute usage. Click its name there to resume later.

## Run locally

Use Python 3.9 or newer. The project uses only the standard library. On Windows, you can use `py -3` wherever the examples say `python3`.

```sh
python3 scheduling.py compare
python3 scheduling.py bound
python3 -m unittest -v
```

The default comparison uses tasks with execution times and periods `2/5` and `4/7`. Their utilization is `34/35`. Rate-monotonic scheduling (RM) first misses the second task's deadline at tick 7. Earliest-deadline-first scheduling (EDF) meets all deadlines over the 35-tick hyperperiod.

To try your own tasks, pass one `--task C/T` per task, where `C` is execution time and `T` is period. Without `--until`, the simulator uses one hyperperiod if it fits within 100,000 ticks.

```sh
python3 scheduling.py compare --task 2/5 --task 3/7 --until 35
```

The custom example passes both schedulability checks with utilization above the RM sufficient bound. This shows why exceeding that bound calls for a closer check.

## Model and results

- Tasks are independent and periodic, release their first jobs at time zero, and have deadlines equal to their periods. The single processor is fully preemptive and has zero scheduling overhead.
- RM gives priority to shorter periods. Liu and Layland's sufficient bound for `n` tasks is `n * (2^(1/n) - 1)`. It approaches `ln(2)` as `n` increases. The comparison also applies fixed-priority response-time analysis as an exact check under this model.
- EDF gives priority to the ready job with the earliest absolute deadline. Under this model, total utilization of at most 1 is necessary and sufficient for EDF schedulability.
- The bound experiment rounds a geometric sequence of periods to integer ticks. Execution times are successive differences, ending with the difference between the last period and twice the first. At the initial execution times each RM job in the first release finishes by the first period. Adding one tick to the longest-period task raises the demand above available processor time at every candidate completion point through its deadline. The experiment compares the construction with the theoretical bound and checks both policies after the increase.
- The trace uses half-open intervals and includes deadlines at the simulation endpoint. Equal priorities are resolved by task name. The simulator drops a job when it misses its deadline so it can continue displaying the schedule.

For the paper's mixed fixed/dynamic priority scheme, use the [full project branch](https://github.com/anuushka-dev/liu-layland-scheduling/tree/reverse-engineer-scheduling).
