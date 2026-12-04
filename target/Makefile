# QNX 8.0 Target Build (QEMU x86_64 & Raspberry Pi 5 aarch64le) + Host Test Target

QCC ?= qcc
HOST_CC ?= gcc
CFLAGS := -std=c11 -O2 -Wall -Wextra

.PHONY: qnx-x86_64 qnx-aarch64 host clean

# Build for QNX 8.0 QEMU x86_64 virtual machine
qnx-x86_64:
	$(QCC) -Vgcc_ntox86_64 $(CFLAGS) -o qnx_pulsescope_probe_x86_64 qnx_pulsescope_probe.c

# Build for QNX 8.0 Raspberry Pi 5 (ARM64)
qnx-aarch64:
	$(QCC) -Vgcc_ntoaarch64le $(CFLAGS) -o qnx_pulsescope_probe_aarch64 qnx_pulsescope_probe.c

# Portable host simulation build (Linux/macOS/MSYS2)
host:
	$(HOST_CC) $(CFLAGS) -D_POSIX_C_SOURCE=200809L -o qnx_pulsescope_probe_host qnx_pulsescope_probe.c

clean:
	rm -f qnx_pulsescope_probe_x86_64 qnx_pulsescope_probe_aarch64 qnx_pulsescope_probe_host qnx_trace.jsonl
