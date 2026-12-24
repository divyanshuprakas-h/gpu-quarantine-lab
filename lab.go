package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	v "k8s.io/api/core/v1"
	r "k8s.io/api/resource/v1"
	m "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/util/sets"
	"k8s.io/dynamic-resource-allocation/cel"
	d "k8s.io/dynamic-resource-allocation/structured"
	"os"
)

const driver = "gpu.lab.example.com"

type classes struct{ class *r.DeviceClass }

func (c classes) List() ([]*r.DeviceClass, error) { return []*r.DeviceClass{c.class}, nil }
func (c classes) Get(name string) (*r.DeviceClass, error) {
	if name != c.class.Name {
		return nil, fmt.Errorf("unknown class %q", name)
	}
	return c.class, nil
}
func selector(expr string) r.DeviceSelector {
	return r.DeviceSelector{CEL: &r.CELDeviceSelector{Expression: expr}}
}
func class() *r.DeviceClass {
	return &r.DeviceClass{TypeMeta: m.TypeMeta{Kind: "DeviceClass", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: "lab-gpu"}, Spec: r.DeviceClassSpec{Selectors: []r.DeviceSelector{selector("device.driver == '" + driver + "'")}}}
}
func slice(index int) *r.ResourceSlice {
	name := fmt.Sprintf("lab-node-%04d", index)
	s := &r.ResourceSlice{TypeMeta: m.TypeMeta{Kind: "ResourceSlice", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: name}, Spec: r.ResourceSliceSpec{Driver: driver, NodeName: &name, Pool: r.ResourcePool{Name: name, Generation: 1, ResourceSliceCount: 1}}}
	for i := 0; i < 8; i++ {
		id := fmt.Sprintf("gpu-%d", i)
		s.Spec.Devices = append(s.Spec.Devices, r.Device{Name: id, Attributes: map[r.QualifiedName]r.DeviceAttribute{"slot": {StringValue: &id}}})
	}
	return s
}
func claim(name string, count int64, slot string) *r.ResourceClaim {
	req := &r.ExactDeviceRequest{DeviceClassName: "lab-gpu", AllocationMode: r.DeviceAllocationModeExactCount, Count: count}
	if slot != "" {
		req.Selectors = []r.DeviceSelector{selector("device.attributes['" + driver + "'].slot == '" + slot + "'")}
	}
	c := &r.ResourceClaim{TypeMeta: m.TypeMeta{Kind: "ResourceClaim", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: name, Namespace: "default"}}
	c.Spec.Devices.Requests = []r.DeviceRequest{{Name: "gpu", Exactly: req}}
	return c
}
func must(err error) {
	if err != nil {
		panic(err)
	}
}
func allocate(slices []*r.ResourceSlice, index int, c *r.ResourceClaim, used sets.Set[d.DeviceID], cache *cel.Cache) []r.DeviceRequestAllocationResult {
	ctx := context.Background()
	a, err := d.NewAllocator(ctx, d.Features{DeviceTaints: true}, d.AllocatedState{AllocatedDevices: used}, classes{class()}, slices, cache)
	must(err)
	node := &v.Node{ObjectMeta: m.ObjectMeta{Name: *slices[index].Spec.NodeName}}
	result, err := a.Allocate(ctx, node, []*r.ResourceClaim{c})
	must(err)
	if len(result) == 0 {
		return nil
	}
	return result[0].Devices.Results
}
func emit(items []any) {
	must(json.NewEncoder(os.Stdout).Encode(map[string]any{"apiVersion": "v1", "kind": "List", "items": items}))
}

const key = "gpu.lab.example.com/fault"

func rule(s *r.ResourceSlice, slot int, effect r.DeviceTaintEffect) *r.DeviceTaintRule {
	if slot < 0 || slot >= len(s.Spec.Devices) {
		panic("invalid slot")
	}
	return &r.DeviceTaintRule{TypeMeta: m.TypeMeta{Kind: "DeviceTaintRule", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: "lab-fault"}, Spec: r.DeviceTaintRuleSpec{
		DeviceSelector: &r.DeviceTaintSelector{Driver: &s.Spec.Driver, Pool: &s.Spec.Pool.Name, Device: &s.Spec.Devices[slot].Name},
		Taint:          r.DeviceTaint{Key: key, Value: "suspect", Effect: effect}}}
}
func diagnostic(id string, effect r.DeviceTaintEffect) *r.ResourceClaim {
	c := claim("diagnostic", 1, id)
	c.Spec.Devices.Requests[0].Exactly.Tolerations = []r.DeviceToleration{{Key: key, Operator: "Equal", Value: "suspect", Effect: effect}}
	return c
}

// Each check is an independent snapshot. No claim is persisted.
func check(s *r.ResourceSlice, c *r.ResourceClaim, want int) []r.DeviceRequestAllocationResult {
	got := allocate([]*r.ResourceSlice{s}, 0, c, sets.New[d.DeviceID](), cel.NewCache(16, cel.Features{}))
	if len(got) != want {
		panic(fmt.Sprintf("%s: expected %d devices, got %d", c.Name, want, len(got)))
	}
	return got
}
func rehearse(slot int, effect r.DeviceTaintEffect, healthy bool) {
	s := slice(0)
	fault := rule(s, slot, effect)
	id := *fault.Spec.DeviceSelector.Device
	check(s, claim("baseline", 8, ""), 8)
	fmt.Printf("Baseline     8/8 available on %s\n", s.Name)
	// Inject the effective taint directly. No API server or rule controller runs here.
	s.Spec.Devices[slot].Taints = []r.DeviceTaint{fault.Spec.Taint}
	fmt.Printf("Fault        %s marked %s\n", id, effect)
	check(s, claim("whole-node", 8, ""), 0)
	check(s, claim("ordinary", 1, id), 0)
	other := check(s, claim("healthy", 7, ""), 7)
	fmt.Print("Usable      ")
	for _, x := range other {
		if x.Device == id {
			panic("quarantine leak")
		}
		fmt.Print(" ", x.Device)
	}
	fmt.Println()
	diag := check(s, diagnostic(id, effect), 1)
	if diag[0].Device != id {
		panic("diagnostic missed its target")
	}
	fmt.Printf("Diagnostic   exact toleration reached %s\n", id)
	if !healthy {
		check(s, claim("retry", 1, id), 0)
		fmt.Println("Hold         failed diagnostic, quarantine retained")
		return
	}
	s.Spec.Devices[slot].Taints = nil
	check(s, claim("restored", 8, ""), 8)
	fmt.Println("Recovered    simulated pass, 8/8 available")
}
func main() {
	slot := flag.Int("slot", 3, "synthetic GPU index (0..7)")
	effect := flag.String("effect", "NoSchedule", "NoSchedule or NoExecute")
	result := flag.String("result", "fail", "simulated diagnostic: pass or fail")
	export := flag.Bool("export", false, "print a clean slice, device rule and diagnostic claim")
	flag.Parse()
	if *slot < 0 || *slot > 7 || (*result != "pass" && *result != "fail") || (*effect != "NoSchedule" && *effect != "NoExecute") {
		flag.Usage()
		os.Exit(2)
	}
	e := r.DeviceTaintEffect(*effect)
	if *export {
		s := slice(0)
		emit([]any{class(), s, rule(s, *slot, e), diagnostic(s.Spec.Devices[*slot].Name, e)})
		return
	}
	rehearse(*slot, e, *result == "pass")
}
