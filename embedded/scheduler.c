#include "FreeRTOS.h"
#include "task.h"
#include "platform.h"

enum {
    MAX_TASKS = 3,
    MAX_TICKS = 120,
    COUNTS_PER_TICK = configCPU_CLOCK_HZ / configTICK_RATE_HZ,
    DISPATCHER = MAX_TASKS,
    IDLE = MAX_TASKS + 1
};

typedef struct {
    unsigned task, release, deadline;
    volatile uint32_t start, finish;
} Job;

typedef struct {
    unsigned cost, period, rank;
    StaticTask_t tcb;
    StackType_t stack[384];
    TaskHandle_t handle;
    Job *volatile current;
} Worker;

typedef struct {
    uint32_t time;
    unsigned id;
} Switch;

static Worker workers[MAX_TASKS];
static StaticTask_t dispatcher_tcb;
static StackType_t dispatcher_stack[768];
static TaskHandle_t dispatcher_handle;
static unsigned num_workers, num_fixed, horizon, iterations;
static Job jobs[MAX_TICKS * MAX_TASKS];
static unsigned job_count;
static uint32_t wake[MAX_TICKS], dispatch_end[MAX_TICKS];
static Switch switches[MAX_TICKS * (MAX_TASKS + 2) + 2];
static unsigned switch_count;
static volatile uint32_t tick_stamp;
static uint32_t origin;
static volatile int recording;

static uint32_t now(void)
{
    return timer_counts() - origin;
}

void vApplicationStackOverflowHook(TaskHandle_t handle, char *name)
{
    (void)handle;
    (void)name;
    panic("Stack overflow");
}

void vApplicationTickHook(void)
{
    tick_stamp = timer_counts();
}

void trace_switch(void *handle)
{
    if (!recording)
        return;
    uint32_t stamp = now();
    unsigned id = handle == dispatcher_handle ? DISPATCHER : IDLE;
    for (unsigned i = 0; i < num_workers; ++i)
        if (handle == workers[i].handle)
            id = i;
    configASSERT(switch_count < sizeof(switches) / sizeof(switches[0]));
    switches[switch_count++] = (Switch){stamp, id};
}

static void run_worker(void *context)
{
    Worker *worker = context;
    for (;;) {
        uint32_t notifications = ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        configASSERT(notifications == 1);
        Job *job = worker->current;
        uint32_t count = worker->cost * iterations;
        job->start = now();
        /* Two instructions per iteration, resumable at either instruction. */
        __asm volatile("1: subs %0, %0, #1\n"
                       "   bne 1b" : "+r"(count) :: "cc", "memory");
        job->finish = now();
    }
}

/* Input is in increasing period order. The first k tasks outrank the EDF group.
 * Equal deadlines go to the earlier input, matching A, B, C in the Python lab. */
static int outranks(unsigned a, unsigned b)
{
    if (a < num_fixed || b < num_fixed)
        return a < b;
    unsigned da = workers[a].current->deadline;
    unsigned db = workers[b].current->deadline;
    return da == db ? a < b : da < db;
}

static void release_jobs(unsigned tick)
{
    int changed = 0;
    for (unsigned i = 0; i < num_workers; ++i) {
        Worker *w = &workers[i];
        if (tick % w->period == 0) {
            w->current = &jobs[job_count++];
            *w->current = (Job){.task=i, .release=tick, .deadline=tick + w->period};
            changed = 1;
        }
    }
    if (!changed)
        return;

    /* A blocked task can occupy a rank but cannot run. The RTOS always runs
     * the highest-ranked ready task. Only a release can change this order. */
    for (unsigned i = 0; i < num_workers; ++i) {
        unsigned rank = MAX_TASKS;
        for (unsigned j = 0; j < num_workers; ++j)
            if (outranks(j, i))
                --rank;
        if (rank != workers[i].rank) {
            vTaskPrioritySet(workers[i].handle, rank);
            workers[i].rank = rank;
        }
        if (workers[i].current->release == tick)
            xTaskNotifyGive(workers[i].handle);
    }
}

static int missed(unsigned tick)
{
    for (unsigned i = 0; i < num_workers; ++i) {
        const Job *job = workers[i].current;
        if (job && job->deadline == tick &&
            (!job->finish || job->finish > tick * COUNTS_PER_TICK))
            return 1;
    }
    return 0;
}

static _Noreturn void report(unsigned stop, uint32_t boundary)
{
    recording = 0;
    taskDISABLE_INTERRUPTS();
    for (unsigned i = 0; i < stop; ++i) {
        write_text("T");
        write_number(i);
        write_number(wake[i]);
        write_number(dispatch_end[i]);
        write_text("\n");
    }
    for (unsigned i = 0; i < job_count; ++i) {
        const Job *job = &jobs[i];
        write_text("J");
        write_number(job->task);
        write_number(job->release);
        write_number(job->deadline);
        write_number(job->start);
        write_number(job->finish);
        write_text("\n");
    }
    for (unsigned i = 0; i < switch_count; ++i) {
        write_text("S");
        write_number(switches[i].time);
        write_number(switches[i].id);
        write_text("\n");
    }
    write_text("END");
    write_number(stop);
    write_number(boundary);
    write_text("\n");
    exit_qemu(0);
}

static void dispatch(void *unused)
{
    (void)unused;
    TickType_t last = xTaskGetTickCount();
    for (unsigned tick = 0; tick <= horizon; ++tick) {
        BaseType_t waited = xTaskDelayUntil(&last, 1);
        configASSERT(waited == pdTRUE);
        configASSERT(xTaskGetTickCount() == last);
        if (tick == 0) {
            origin = tick_stamp;
            recording = 1;
            trace_switch(dispatcher_handle);
        }
        uint32_t stamp = now();
        if (missed(tick) || tick == horizon)
            report(tick, stamp);
        wake[tick] = stamp;
        release_jobs(tick);
        dispatch_end[tick] = now();
    }
    panic("No final boundary");
}

/* Semihost argument: fixed count, run length, iterations per cost unit,
 * then up to three cost/period pairs, with colons between decimal fields. */
static void read_scenario(void)
{
    char command[96];
    read_command(command, sizeof(command));
    unsigned fields[3 + 2 * MAX_TASKS] = {0};
    unsigned index = 0;
    for (char *p = command; *p; ++p) {
        if (*p == ':') {
            ++index;
            configASSERT(index < sizeof(fields) / sizeof(fields[0]));
        } else {
            configASSERT(*p >= '0' && *p <= '9' && fields[index] < 100000);
            fields[index] = fields[index] * 10 + (*p - '0');
        }
    }
    configASSERT(index >= 4 && index % 2 == 0);
    num_workers = (index - 2) / 2;
    num_fixed = fields[0];
    horizon = fields[1];
    iterations = fields[2];
    configASSERT(num_fixed <= num_workers && horizon && horizon <= MAX_TICKS);
    configASSERT(iterations && iterations <= 100000);
    for (unsigned i = 0; i < num_workers; ++i) {
        Worker *w = &workers[i];
        w->cost = fields[3 + 2*i];
        w->period = fields[4 + 2*i];
        configASSERT(w->cost && w->cost <= w->period && w->period <= horizon);
        configASSERT(horizon % w->period == 0);
        configASSERT(i == 0 || workers[i-1].period <= w->period);
    }
}

void start_experiment(void)
{
    read_scenario();
    for (unsigned i = 0; i < num_workers; ++i) {
        Worker *w = &workers[i];
        w->rank = MAX_TASKS - i;
        w->handle = xTaskCreateStatic(run_worker, "worker", 384, w, w->rank,
                                      w->stack, &w->tcb);
        configASSERT(w->handle);
    }
    dispatcher_handle = xTaskCreateStatic(dispatch, "release", 768, NULL,
                                         configMAX_PRIORITIES - 1,
                                         dispatcher_stack, &dispatcher_tcb);
    configASSERT(dispatcher_handle);
    start_timer();
    vTaskStartScheduler();
}
