# Quarantine the GPU, Not the Node: Device-Level Fleet Reliability With DRA

## 00:00–02:00 · One fault, eight devices

- Show an eight-device worker with one suspect slot.
- Ask which jobs would lose capacity if the operator cordoned the node.

## 02:00–05:00 · Find the device

- Read the container’s resource health entry and identify the claim.
- Match driver, pool and device to the published inventory.
- Decide when an ambiguous report needs human investigation.

## 05:00–09:00 · Quarantine and diagnose

- Scope a NoSchedule rule to gpu-3.
- Fit a seven-device claim alongside a one-device diagnostic.
- Explain how the selector picks the target and the toleration permits access.

## 09:00–13:00 · Follow two existing consumers

- Track the Pods on gpu-3 and gpu-4 by UID.
- Compare NoSchedule with NoExecute.
- Read the device eviction event and check the neighboring claim.

## 13:00–17:00 · Ask what happens to a gang

- Require both workers for initial placement. Make one requested device ineligible.
- Compare the allocation failure with the group minimum event.
- Clear the rule, let both bind, then repeat the fault. Discuss restart policy after eviction.

## 17:00–20:00 · Separate quota from binding

- Show an eight-device Kueue reservation and the pending Pod.
- Restore eligibility and follow the same Pod to its eight allocated IDs.

## 20:00–23:00 · Return to service

- Keep the rule after a failed diagnostic. Retry an ordinary claim.
- Recheck identity, independent taints and diagnostic evidence before clearance.
- Verify both the waiting consumer and the full-node allocation.

## 23:00–25:00 · Audience questions

- Which signal would justify eviction in your fleet?
- Who owns recovery if a distributed job loses one worker?
