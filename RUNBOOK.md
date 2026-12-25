# Operator runbook

Use the lab to practice a decision. The scripts create synthetic resources in a new kind cluster. The example device names, broad Pod toleration for KWOK and simulated health report are specific to that environment.

## 1. Establish identity before making a change

Record the alert time, Pod UID, namespace, node and claim. Inspect the Pod, its ResourceClaim allocation and the corresponding ResourceSlice. Resolve the complete driver, pool and device identity. A slot name alone can repeat across pools. If the driver reports a CDI identifier, resolve it with the driver before attempting a match.

For a local rehearsal, run the following from the repository root.

```sh
python3 detect.py health.json
sh run.sh -slot 3 -effect NoSchedule -result fail
```

The detector accepts a Pod status snapshot with a claim named gpu. It prints a proposed rule only for one unambiguous unhealthy device in the fixture. Missing status, conflicting samples, another pool or unknown health require investigation. A healthy sample never authorizes automatic clearance. In a real incident also verify recency and corroborate with driver telemetry.

## 2. Limit new allocations

Review the proposed selector and the incident owner. Prefer NoSchedule when current workloads can safely continue. Check the rule stored by the API server and look for an allocation failure on a new ordinary claim pinned to the affected device. Check neighboring IDs separately. If multiple devices or node-level dependencies are involved, reassess whether isolation at device scope is appropriate.

## 3. Decide whether to interrupt running work

Coordinate checkpointing and restart with workload owners before escalating to NoExecute. Inspect existing device tolerations. Record which Pod UID the DeviceTaintManagerEviction event targets and confirm deletion. Check the surviving consumers, their allocations and application progress. A bound peer can still be waiting for its missing rank. The workload controller must handle recovery.

## 4. Diagnose and hold

Use a trusted diagnostic workload with a matching device toleration and a selector for the specific device. Restrict who can submit these claims. Verify the actual assignment before testing. Release the diagnostic claim after use. Keep the rule for failed, incomplete or stale results. The pause container in this lab only proves placement. Hardware diagnosis requires a device-specific test.

## 5. Restore deliberately

Verify the exact device, repair evidence, fresh health signals, rule UID and other taints. Remove only the incident-owned rule after an authorized pass. Never overwrite driver-owned ResourceSlices. Confirm an ordinary request can bind the restored ID and the expected healthy set is usable. If the fault recurs, reinstate isolation and escalate. Record timestamps and outcomes.

## 6. Reproduce in disposable clusters

Use a Linux host with Docker, kubectl, kind v0.33.0, Python 3.10+ and PyYAML 6.0.3. The scripts fetch public images and manifests. Each command uses a temporary kubeconfig, prints results and deletes its own cluster on exit.

```sh
bash live.sh placement
bash live.sh eviction
bash live.sh quota
```

- **placement** checks ordinary, diagnostic and recovery claims. A pending claim needs a UID-matched scheduler event.
- **eviction** examines a two-member PodGroup before and after binding. Compare the DRA and group events, then the actual eviction.
- **quota** enables a Kueue device class mapping and checks the Job owner UID, reservation, Pod and generated claim. A reservation does not guarantee a fit.

If a run fails, expand **Check quarantine** in GitHub Actions. Inspect node readiness, stored rule scope, claim IDs, Pod events and Kueue controller availability. A timeout is inconclusive. Never treat a failed run as authorization to clear a device.
