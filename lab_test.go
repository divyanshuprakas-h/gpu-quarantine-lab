package main

import (
	r "k8s.io/api/resource/v1"
	"testing"
)

func TestEverySlot(t *testing.T) {
	for _, e := range []r.DeviceTaintEffect{"NoSchedule", "NoExecute"} {
		for i := 0; i < 8; i++ {
			for _, pass := range []bool{false, true} {
				rehearse(i, e, pass)
			}
		}
	}
}
func TestWrongToleration(t *testing.T) {
	s := slice(0)
	s.Spec.Devices[0].Taints = []r.DeviceTaint{rule(s, 0, "NoExecute").Spec.Taint}
	check(s, diagnostic("gpu-0", "NoSchedule"), 0)
	c := diagnostic("gpu-0", "NoExecute")
	c.Spec.Devices.Requests[0].Exactly.Tolerations[0].Value = "other"
	check(s, c, 0)
}

func TestIndependentFaults(t *testing.T) {
	s := slice(0)
	for _, slot := range []int{3, 5} {
		s.Spec.Devices[slot].Taints = []r.DeviceTaint{rule(s, slot, "NoSchedule").Spec.Taint}
	}
	check(s, claim("seven", 7, ""), 0)
	check(s, claim("six", 6, ""), 6)
	s.Spec.Devices[3].Taints = nil
	check(s, claim("restored", 1, "gpu-3"), 1)
	check(s, claim("still-blocked", 1, "gpu-5"), 0)
	check(s, claim("all", 8, ""), 0)
}

func TestUnrelatedTaintStillBlocksDiagnostic(t *testing.T) {
	s := slice(0)
	s.Spec.Devices[3].Taints = []r.DeviceTaint{
		rule(s, 3, "NoSchedule").Spec.Taint,
		{Key: "lab.example.com/other", Effect: "NoSchedule"},
	}
	check(s, diagnostic("gpu-3", "NoSchedule"), 0)
}
