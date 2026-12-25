"""Convert verbose Go rehearsal output into the checked-in device matrix."""
import csv
import itertools
import sys


def records(lines):
    observed = set()
    for i, line in enumerate(lines):
        if not line.startswith("Fault "):
            continue
        _, slot, _, effect = line.split()
        healthy = sorted(lines[i+1].split()[1:])
        diagnostic = lines[i+2].split()[-1]
        outcome = lines[i+3].split()[0]
        result = {"Hold": "fail", "Recovered": "pass"}[outcome]
        key = (effect, slot, result)
        if key in observed or diagnostic != slot or healthy != sorted(devices - {slot}):
            raise ValueError(f"invalid or duplicate rehearsal: {key}")
        observed.add(key)
        yield [effect, slot, " ".join(healthy), diagnostic, result, outcome]
    expected = set(itertools.product(["NoSchedule", "NoExecute"], devices, ["pass", "fail"]))
    if observed != expected:
        raise ValueError(f"unexpected test coverage: {expected ^ observed}")


devices = {f"gpu-{i}" for i in range(8)}
if __name__ == "__main__":
    rows = list(records(sys.stdin.read().splitlines()))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["effect", "suspect", "healthy_ids", "diagnostic_id", "simulated_result", "outcome"])
    writer.writerows(rows)
