# Experiment log

## 24 December 2026

- Modeled an eight-device pool and applied an effective taint to a single slot.
- Checked all 32 combinations of target slot, taint effect and simulated diagnostic outcome. Added negative tests for incorrect toleration values and effects.
- Exported a scoped DeviceTaintRule and diagnostic claim. Added a Kueue Job requesting the original eight-device quota.
- Next experiment: compare Workload admission with Pod binding on a disposable cluster, then observe eviction of an existing consumer separately.

## 25 December 2026

- [First live run](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762421343) verified simultaneous healthy and diagnostic allocations, independent Pod eviction and Kueue admission while binding was blocked.
- [Second live run](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762715516) used a synthetic health report and followed a two-worker gang from pending to binding and selective eviction.
- Added a [32-row replay](allocator.csv), [operator runbook](RUNBOOK.md), [experiment record](RESULTS.md) and [25-minute outline](TALK.md). The [repeat workflow](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762990326) includes the byte-for-byte comparison.
