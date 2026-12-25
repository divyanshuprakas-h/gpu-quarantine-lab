# Experiment log

## 25 December 2026 · Offline replay

[All 32 rows](allocator.csv) cover eight target slots, two effects and two simulated diagnostic outcomes. Six Go tests cover device selection, independent faults, incorrect tolerations, unrelated taints and API validation. Seven Python tests cover scope, evidence and health input. Run `sh check.sh` to compare the CSV byte for byte and the exported fixture as JSON.

| Input | Result |
|---|---|
| Clean pool | Eight devices allocated |
| One fault, either effect | Eight-device and ordinary suspect-slot requests could not fit. All seven other IDs fit together. |
| Diagnostic with correct selector and toleration | Reached the selected ID in all 32 cases |
| Simulated failure / pass | 16 holds and 16 full recoveries |
| Two faults on gpu-3 and gpu-5 | Six eligible. Clearing gpu-3 left gpu-5 blocked. |
| Wrong effect, wrong value or additional unrelated taint | Diagnostic could not allocate |

## Live Kubernetes observations

The [initial run](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762421343) used independent consumers. The [expanded run](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762715516) used a two-member PodGroup in the eviction phase and derived the rule from synthetic Pod health. The phases ran in separate clusters.

### 1. Placement and recovery

[Placement log](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762715516/job/160021430607)

The clean eight-device control bound. After the rule targeted gpu-3, the ordinary seven-device claim held gpu-0, gpu-1, gpu-2, gpu-4, gpu-5, gpu-6 and gpu-7 while the diagnostic held gpu-3. With the rule retained, a fresh ordinary retry failed even after those allocations were removed. After clearance the original waiting consumer bound gpu-3. A separate full-width check then obtained all eight IDs.

### 2. Existing consumers and gang placement

[Independent Pods](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762421343/job/160020494449) · [PodGroup log](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762715516/job/160021430694)

Two workers requested different IDs on the same node. Before binding, a NoSchedule rule on gpu-3 blocked the two-member group. The affected Pod showed a claim allocation failure and the peer showed a minimum-count failure. Neither bound during ten checks spaced two seconds apart. Clearing the rule allowed both original Pods to bind.

After binding, both Pods remained present and bound at the 20-second NoSchedule recheck. Changing the effect to NoExecute produced a DeviceTaintManagerEviction event for the gpu-3 Pod and that Pod disappeared. The original gpu-4 Pod remained bound. The group minimum governed initial placement here. Application recovery after losing a rank is a separate responsibility.

| Expanded run identity | Pod UID |
|---|---|
| Affected member | 0708159d-a28b-4acc-a528-751907e22720 |
| Surviving peer | 1890e257-daa1-44c1-9d53-51a18931e0c9 |
| Kueue Job Pod | a429fc4d-efe8-4ea5-88fb-ebb9594630bc |

### 3. Admission and binding

[Quota log](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/runs/51762715516/job/160021430797)

The mapped queue reserved eight units of example.com/gpu. The Job Pod had a FailedScheduling event for claim allocation and remained unbound at the 15-second recheck. After clearance the same Pod UID obtained all eight IDs on lab-node-0000. This result applies to the [tested mapping](quota.yaml). A topology-aware feasibility configuration could produce a different admission decision.

## Evidence boundaries

Pending checks require a scheduling event for the specific Pod UID. Eviction requires a device-controller deletion event and Pod disappearance. Claims are checked for exact driver, pool, device set and cardinality. The observations are functional checks on simulated inventory. They do not measure failure rates, detection latency, GPU throughput or distributed training recovery.
