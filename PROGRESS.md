# Experiment log

## 24 December 2026

- Modeled an eight-device pool and applied an effective taint to a single slot.
- Checked all 32 combinations of target slot, taint effect and simulated diagnostic outcome. Added negative tests for incorrect toleration values and effects.
- Exported a scoped DeviceTaintRule and diagnostic claim. Added a Kueue Job requesting the original eight-device quota.
- Next experiment: compare Workload admission with Pod binding on a disposable cluster, then observe eviction of an existing consumer separately.
