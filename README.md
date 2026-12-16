# Liu–Layland scheduling reproduction

A runnable reproduction of the core uniprocessor results from C. L. Liu and James W. Layland, [*Scheduling Algorithms for Multiprogramming in a Hard-Real-Time Environment*](https://doi.org/10.1145/321738.321743), *Journal of the ACM* 20(1), 46–61, 1973.

## Rebuild the scheduler yourself

Start with the first five ticks of an unknown schedule. Predict the next job, write the rules that produce the trace, then test them against the paper's three-task example. Each exercise has a check you can run as you go. The notebook uses only standard Python and runs independently of the command-line demo.

[Open the interactive notebook in Colab](https://colab.research.google.com/github/anuushka-dev/liu-layland-scheduling/blob/reverse-engineer-scheduling/Rebuild.ipynb) · [Read the exercises on GitHub](Rebuild.ipynb)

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

The command-line demo covers RM and EDF. Step 10 of the notebook explores the paper's mixed policy with one fixed-priority task.
