#include "platform.h"
#include <stddef.h>

extern uint32_t _stack_top, _bss_start, _bss_end;
extern void vPortSVCHandler(void);
extern void xPortPendSVHandler(void);
extern void xPortSysTickHandler(void);
extern void start_experiment(void);

void reset_handler(void)
{
    for (uint32_t *p = &_bss_start; p < &_bss_end; ++p)
        *p = 0;
    start_experiment();
    panic("Scheduler returned");
}

static void fault(void)
{
    panic("Cortex-M fault");
}

__attribute__((section(".vectors"), used))
const uintptr_t vectors[16] = {
    [0] = (uintptr_t)&_stack_top,
    [1] = (uintptr_t)reset_handler,
    [2] = (uintptr_t)fault,
    [3] = (uintptr_t)fault,
    [4] = (uintptr_t)fault,
    [5] = (uintptr_t)fault,
    [6] = (uintptr_t)fault,
    [11] = (uintptr_t)vPortSVCHandler,
    [14] = (uintptr_t)xPortPendSVHandler,
    [15] = (uintptr_t)xPortSysTickHandler,
};

/* Only the C headers and compiler runtime are required by this freestanding build. */
void *memset(void *dest, int value, size_t size)
{
    unsigned char *p = dest;
    while (size--)
        *p++ = (unsigned char)value;
    return dest;
}

/* CMSDK Timer 0 on MPS2-AN385. Its 25 MHz down-counter runs through interrupts. */
#define TIMER_CTRL   (*(volatile uint32_t *)0x40000000)
#define TIMER_VALUE  (*(volatile uint32_t *)0x40000004)
#define TIMER_RELOAD (*(volatile uint32_t *)0x40000008)

void start_timer(void)
{
    TIMER_RELOAD = UINT32_MAX;
    TIMER_CTRL = 1;
}

uint32_t timer_counts(void)
{
    return UINT32_MAX - TIMER_VALUE;
}

/* Use the Arm semihosting ABI for configuration and post-run output only. */
static int semihost(int operation, const void *data)
{
    register int result __asm("r0") = operation;
    register const void *arg __asm("r1") = data;
    __asm volatile("bkpt 0xab" : "+r"(result) : "r"(arg) : "memory");
    return result;
}

void read_command(char *buffer, unsigned capacity)
{
    uintptr_t args[] = {(uintptr_t)buffer, capacity};
    if (semihost(0x15, args) != 0 || args[1] >= capacity)
        panic("Invalid QEMU command");
    buffer[args[1]] = '\0';
}

void write_text(const char *text)
{
    semihost(0x04, text);
}

void write_number(uint32_t number)
{
    char buf[12];
    char *p = buf + sizeof(buf);
    *--p = '\0';
    do {
        *--p = '0' + number % 10;
        number /= 10;
    } while (number);
    *--p = ',';
    write_text(p);
}

_Noreturn void exit_qemu(unsigned status)
{
    const uint32_t args[] = {0x20026, status};
    semihost(0x20, args);
    for (;;) {}
}

_Noreturn void panic(const char *reason)
{
    write_text("ERROR ");
    write_text(reason);
    write_text("\n");
    exit_qemu(1);
}
