# Zero-to-RT: Building, Profiling, and Debugging a QNX 8.0 Neutrino Message-Passing Loop on QEMU (No Hardware Required)

> **Codelab Target:** QNX Software Development Platform (SDP) 8.0 • **Runtime:** QEMU `x86_64` (or Raspberry Pi 5 `aarch64le`) • **Time:** ~20 minutes • **Cost:** `$0`

---

## What You Will Learn

1. How QNX 8.0 Neutrino's synchronous **microkernel IPC** (`ChannelCreate`, `ConnectAttach`, `MsgSend`, `MsgReceive`, `MsgReply`) achieves deterministic real-time behavior.
2. How to cross-compile a C11 IPC telemetry probe (`target/qnx_pulsescope_probe.c`) for **QNX 8.0 on QEMU `x86_64`** using `qcc`—with zero physical hardware.
3. How to capture microsecond-precision cycle timings (`ClockCycles()` + `SYSPAGE_ENTRY(qtime)->cycles_per_sec`).
4. How to diagnose **real-time budget breaches** and **priority-inversion stalls** using `QNX-PulseScope`.

---

## Module 1: Setting Up QNX Everywhere (SDP 8.0) & QEMU (`$0`)

1. Register for the free **QNX Everywhere** non-commercial developer license and install **QNX SDP 8.0** + **QNX Software Center** on Windows, macOS, or Linux.
2. Source the SDP 8.0 environment script before compiling:
   ```bash
   # Linux / macOS
   source ~/qnx800/qnxsdp-env.sh

   # Windows PowerShell (call qnxsdp-env.bat in cmd or import env)
   C:\qnx800\qnxsdp-env.bat
   ```
3. Boot the official QNX 8.0 `x86_64` QEMU target image via **QNX Virtual Machine Manager** or `mkqnximage --type=qemu --arch=x86_64 --run`. Confirm SSH/networking is reachable (`ping <QEMU_IP>`).

---

## Module 2: Anatomy of QNX 8.0 Synchronous IPC & Priority Inheritance

Unlike monolithic kernels where drivers run in shared kernel space, QNX 8.0 runs device drivers and services as isolated user-space processes communicating through kernel-managed **Channels** and **Connections**:

```text
High-Prio Client (Prio 28)          Low-Prio Server (Prio 10)
         │                                     │
         ├─── MsgSend(coid, req, rep) ────────►│  (Server inherits Prio 28!)
         │    [CLIENT BLOCKS: REPLY-BLOCKED]   │  Reads sensor / computes reply
         │◄── MsgReply(rcvid, EOK, rep) ───────┤  (Server reverts to Prio 10)
```

### Why Priority Inversion Happens
If a high-priority safety loop (`client_prio = 28`) calls `MsgSend()` to a channel whose server disabled priority inheritance (`_NTO_CHF_FIXED_PRIO`), or depends on a shared resource held by a priority-10 logger thread, the safety loop stalls at priority 10 while medium-priority tasks preempt it!

---

## Module 3: Cross-Compiling the QNX 8.0 C11 Probe

Inspect `target/qnx_pulsescope_probe.c`:
- Guarded with `#ifdef __QNXNTO__`, it creates a non-fixed-priority channel (`ChannelCreate(_NTO_CHF_UNBLOCK | _NTO_CHF_DISCONNECT)`), spawns a worker server loop (`MsgReceive` / `MsgReply`), and timestamps round-trip `MsgSend` latency using hardware-monotonic `ClockCycles()` divided by `SYSPAGE_ENTRY(qtime)->cycles_per_sec`.

Compile for QEMU `x86_64` (or Raspberry Pi 5 `aarch64le`):
```bash
cd target
make qnx-x86_64
# Optional Raspberry Pi 5 target:
# make qnx-aarch64
```

Copy the compiled binary onto your running QEMU QNX 8.0 VM and run 200 cycles:
```bash
scp qnx_pulsescope_probe_x86_64 qnxuser@<QEMU_IP>:/tmp/
ssh qnxuser@<QEMU_IP> "/tmp/qnx_pulsescope_probe_x86_64 200 /tmp/live_trace.jsonl"
scp qnxuser@<QEMU_IP>:/tmp/live_trace.jsonl ../data/traces/
```

---

## Module 4: Profiling Latency & Catching Priority Inversions

Run the host-side `QNX-PulseScope` CLI against both nominal and faulty traces:

```bash
PYTHONPATH=src python -m pulsescope analyze data/traces/nominal.jsonl
PYTHONPATH=src python -m pulsescope analyze data/traces/priority_inversion.jsonl
```

Sample output on a priority-inversion trace:
```text
# QNX-PulseScope Trace Audit — priority_inversion.jsonl
- Health Status: CRITICAL (8 IPC events)
- Latency: p50=166.75us | p95=517.86us | p99=531.41us | max=534.8us | jitter=364.66us
- Deadline Breaches: 3 | Priority Inversions: 3
```

---

## Module 5: Interactive Root-Cause Exploration

Launch the local telemetry UI (or open the static GitHub Pages sandbox):
```bash
PYTHONPATH=src python -m pulsescope serve --port 8091
```
1. Toggle **Nominal 1kHz Loop** → observe tight `0–100 µs` distribution and `NOMINAL` badge.
2. Switch to **Priority Inversion** → observe `client_prio 28` blocked on `inherited_prio 10` (`prio_gap = 18`) and follow the remediation hint (`_NTO_CHF_FIXED_PRIO=0`).
3. Drag the **RT Latency Budget** slider to validate worst-case margins for your 1kHz or 4kHz control loop.

---

## Module 6: Automated Regression Verification

Run the automated test suite to verify percentile calculation, priority-inversion detection, CLI exit status, and HTTP API endpoints:
```bash
python -m unittest discover -s tests -v
```
