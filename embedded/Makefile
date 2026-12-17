# FreeRTOS V11.2.0, with its unmodified Cortex-M3 port.
KERNEL_REV := 0adc196d4bd52a2d91102b525b0aafc1e14a2386
KERNEL_SHA := 6af5d78e39a5237b63faaafdc31672c87b27b68e713e2a57d3528aa3a4c1cee8
KERNEL := build/FreeRTOS-Kernel-$(KERNEL_REV)
PORT := $(KERNEL)/portable/GCC/ARM_CM3
CC := arm-none-eabi-gcc
CFLAGS := -mcpu=cortex-m3 -mthumb -std=c11 -O2 -g -ffreestanding \
          -ffunction-sections -fdata-sections -Wall -Wextra -Werror \
          -I. -I$(KERNEL)/include -I$(PORT) -idirafter /usr/include/newlib

.PHONY: run firmware
run: firmware
	python3 experiment.py

firmware: build/scheduler.elf

build/scheduler.elf: scheduler.c platform.c platform.h FreeRTOSConfig.h mps2.ld Makefile $(KERNEL)/.ready
	$(CC) $(CFLAGS) scheduler.c platform.c $(KERNEL)/tasks.c $(KERNEL)/list.c \
		$(PORT)/port.c -nostdlib -T mps2.ld -Wl,--gc-sections -lgcc -o $@

$(KERNEL)/.ready:
	mkdir -p build
	curl -fLsS --retry 2 https://codeload.github.com/FreeRTOS/FreeRTOS-Kernel/tar.gz/$(KERNEL_REV) -o build/kernel.tar.gz
	echo "$(KERNEL_SHA)  build/kernel.tar.gz" | sha256sum --check
	tar -xzf build/kernel.tar.gz -C build
	touch $@
