#pragma once

#include "platform.h"

#define configCPU_CLOCK_HZ                      25000000UL
#define configTICK_RATE_HZ                      1000
#define configTICK_TYPE_WIDTH_IN_BITS            TICK_TYPE_WIDTH_32_BITS
#define configMAX_PRIORITIES                    5
#define configMAX_SYSCALL_INTERRUPT_PRIORITY    0x80
#define configMINIMAL_STACK_SIZE                256
#define configUSE_PREEMPTION                    1
#define configUSE_TIME_SLICING                  0
#define configSUPPORT_DYNAMIC_ALLOCATION        0
#define configSUPPORT_STATIC_ALLOCATION         1
#define configKERNEL_PROVIDED_STATIC_MEMORY     1
#define configUSE_IDLE_HOOK                     0
#define configUSE_TICK_HOOK                     1
#define configUSE_TIMERS                        0
#define configCHECK_FOR_STACK_OVERFLOW          2
#define INCLUDE_vTaskPrioritySet                1
#define INCLUDE_xTaskDelayUntil                 1
#define INCLUDE_vTaskSuspend                    1
#define configASSERT(test) do { if (!(test)) panic("RTOS assertion"); } while (0)
#define traceTASK_SWITCHED_IN() trace_switch(pxCurrentTCB)
