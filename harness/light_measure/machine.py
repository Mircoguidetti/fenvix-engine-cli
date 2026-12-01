"""Machine record of a light-measure run (pattern of harness/parallel_measure/measure.py:157-163)."""
import os


def _read1(path):
    try:
        with open(path) as f:
            return f.read().strip() or "UNKNOWN"
    except OSError:
        return "UNKNOWN"


def _cpu_model():
    try:
        return next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    except (OSError, StopIteration):
        return "UNKNOWN"


def _mem_total_kb():
    try:
        for l in open("/proc/meminfo"):
            if l.startswith("MemTotal:"):
                return int(l.split()[1])
    except OSError:
        pass
    return None


def record():
    return {
        "cpu_model": _cpu_model(),
        "nproc": os.cpu_count(),
        "mem_total_kb": _mem_total_kb(),
        "host": _read1("/etc/hostname"),
        "boot_id": _read1("/proc/sys/kernel/random/boot_id"),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(record(), indent=1))
