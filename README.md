# QNX-PulseScope — QNX 8.0 IPC Latency & Priority-Inversion Profiler

A `$0`-capital developer tooling suite & interactive hands-on Codelab for **QNX 8.0 Neutrino RTOS** (targeting **QEMU `x86_64`** and **Raspberry Pi 5 `aarch64le`**).

- **Main Track:** Developer Tooling & Host Tools (`QNX Global Hackathon`)
- **Bonus Track 1:** Best Codelab / Tutorial (`CODELAB.md`)
- **Bonus Track 2:** Best Use of QNX-specific Technologies (`MsgSend` / `MsgReceive` / `MsgReply`, `ChannelCreate`, `ClockCycles()`, `SYSPAGE_ENTRY(qtime)`)

---

## Quick Start

```bash
# 1. Run automated unit + loopback HTTP E2E tests
python -m unittest discover -s tests -v

# 2. Analyze a QNX IPC trace via CLI
set PYTHONPATH=src
python -m pulsescope analyze data/traces/priority_inversion.jsonl

# 3. Start interactive telemetry dashboard (http://127.0.0.1:8091)
python -m pulsescope serve --port 8091
```

## Cross-Compile for QNX 8.0 (QEMU / Raspberry Pi 5)

```bash
source ~/qnx800/qnxsdp-env.sh
cd target
make qnx-x86_64    # QEMU x86_64
make qnx-aarch64   # Raspberry Pi 5
```

See [CODELAB.md](./CODELAB.md) for the complete 6-module step-by-step tutorial.
