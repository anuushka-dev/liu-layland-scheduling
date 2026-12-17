#pragma once

#include <stdint.h>

void start_timer(void);
uint32_t timer_counts(void);
void trace_switch(void *handle);
void read_command(char *buffer, unsigned capacity);
void write_text(const char *text);
void write_number(uint32_t number);
_Noreturn void panic(const char *reason);
_Noreturn void exit_qemu(unsigned status);
