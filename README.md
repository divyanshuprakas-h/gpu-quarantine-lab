# GPU quarantine lab

One device fails on an eight-GPU node. Can a normal claim still use the other
seven while a diagnostic claim reaches the affected device?

**Yes, in the allocator.** The test requests all seven healthy slots together,
rejects a request for eight and checks that a diagnostic claim selects the
exact suspect slot. A failed diagnostic leaves the device unavailable.

[Demo](demo.mp4) · [Example resources](fixture.json) · [Progress](PROGRESS.md)

## Reproduce the experiment

Use a Kubernetes source checkout with its vendored dependencies and matching Go toolchain.
The reference run used Go 1.27.0 on macOS arm64 and [Kubernetes at 765dd1d](https://github.com/kubernetes/kubernetes/tree/765dd1d145814464051056c0eff14b7357eace82).
Run these commands from the repository root. Skip the clone if you already have this checkout.

```sh
git clone --filter=blob:none --no-checkout https://github.com/kubernetes/kubernetes.git ../kubernetes-lab
export KUBE_SRC="$(cd ../kubernetes-lab && pwd)"
git -C "$KUBE_SRC" checkout 765dd1d145814464051056c0eff14b7357eace82
sh run.sh test
```

The launcher compiles named files inside the Kubernetes workspace to use the
[upstream allocator](https://github.com/kubernetes/kubernetes/blob/765dd1d145814464051056c0eff14b7357eace82/staging/src/k8s.io/dynamic-resource-allocation/structured/allocator.go).
It does not write to the checkout. No cluster credentials are needed for the offline checks.

```sh
sh run.sh -slot 3 -effect NoSchedule -result fail
sh run.sh -slot 3 -effect NoExecute -result pass
sh run.sh -slot 3 -export > resources.json
```

## Reading the output

1. Establish that a claim for eight devices fits.
2. Inject a synthetic fault into one ResourceSlice device. The exported
   DeviceTaintRule scopes the fault by driver, pool and device name. The
   offline run applies the equivalent taint directly in memory.
3. Confirm a normal request for that slot fails. Request the remaining seven
   together and inspect every device ID.
4. Pair a matching toleration with a CEL slot selector. A toleration alone
   permits a device but does not direct a diagnostic to it.
5. Keep the taint on failure. After a simulated pass, clear the injected taint
   and check that eight devices fit again.

Each allocation uses a separate snapshot. This is a policy rehearsal. There
is no real health sensor, running workload eviction, driver repair or persistent
controller. NoExecute and NoSchedule are both checked for new allocations.
Only a live eviction controller can demonstrate what happens to an existing Pod.

## Disposable cluster runbook

Start with a fresh KWOK node named lab-node-0000, with the same hostname label.
Use a control plane serving resource.k8s.io/v1 DeviceTaintRule. Set LAB to its
context. Never target a production driver or edit a driver-owned ResourceSlice.

```sh
kubectl --context "$LAB" create --dry-run=server -f fixture.json
kubectl --context "$LAB" create -f fixture.json
kubectl --context "$LAB" get devicetaintrule lab-fault -o yaml
```

The fixture contains a synthetic inventory and an unbound diagnostic claim.
A consumer Pod is required for scheduler allocation. For the untainted
control, omit the DeviceTaintRule on a fresh cluster. Compare Pod events
and allocated device IDs, then remove the lab rule only after a successful
diagnostic. Inspect any remaining taints before admitting normal jobs.

## Optional Kueue experiment

Use only a disposable KWOK cluster with the lab inventory. Install Kueue with
v1beta2 APIs, a running Kubernetes resource claim controller and the following
fragment merged into the Kueue manager configuration before startup.

```yaml
resources:
  deviceClassMappings:
  - name: example.com/gpu
    deviceClassNames: [lab-gpu]
```

With one eight-device node and no other allocations, create the queue and Job
from [quota.yaml](quota.yaml). Inspect admission separately from Pod binding.

```sh
kubectl --context "$LAB" create -f quota.yaml
kubectl --context "$LAB" -n default get workloads,pods,resourceclaims -o wide
kubectl --context "$LAB" -n default describe pods -l job-name=lab-quota-probe
```

Compare two fresh runs, with and without a device taint. The question is whether
quota for eight devices can be admitted while only seven are eligible. Check
Workload admission conditions and Pod scheduling events. Do not infer capacity
from quota alone. This cluster experiment has not been run here. Destroy the
disposable cluster after collecting results. The pause container will not finish by itself.

References: [DRA](https://kubernetes.io/docs/concepts/resource-management/dynamic-resource-allocation/),
[KWOK](https://kwok.sigs.k8s.io/docs/user/kwok-in-cluster/),
[Kueue device class mappings](https://kueue.sigs.k8s.io/docs/tasks/manage/setup_dra/).
