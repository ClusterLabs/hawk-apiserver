package crmsh

import (
	"context"
	"fmt"
)

// NodeShow shows a named node, or all nodes when node is empty.
func NodeShow(ctx context.Context, node string) (string, error) {
	if node == "" {
		return run(ctx, "node", "show", false)
	}
	if err := validateIdentifiers(node); err != nil {
		return "", err
	}
	return run(ctx, "node", "show", false, node)
}

// NodeServer reports server addresses or names for the selected nodes.
func NodeServer(ctx context.Context, nodes ...string) (string, error) {
	if err := validateIdentifiers(nodes...); err != nil {
		return "", err
	}
	return run(ctx, "node", "server", false, nodes...)
}

// StandbyLifetime determines whether standby persists across a reboot.
type StandbyLifetime string

const (
	StandbyUntilReboot StandbyLifetime = "reboot"
	StandbyForever     StandbyLifetime = "forever"
)

// StandbyOptions selects named nodes or explicitly selects all nodes.
// The zero lifetime uses the crmsh default.
type StandbyOptions struct {
	Nodes    []string
	All      bool
	Lifetime StandbyLifetime
}

// NodeStandby changes whether the selected nodes are in standby.
func NodeStandby(ctx context.Context, enabled bool, options StandbyOptions) error {
	if options.All == (len(options.Nodes) != 0) {
		return fmt.Errorf("standby requires named nodes or an explicit all-node selection")
	}
	if err := validateIdentifiers(options.Nodes...); err != nil {
		return err
	}
	if options.Lifetime != "" && options.Lifetime != StandbyUntilReboot && options.Lifetime != StandbyForever {
		return fmt.Errorf("invalid standby lifetime %q", options.Lifetime)
	}

	args := append([]string(nil), options.Nodes...)
	if options.All {
		args = append(args, "--all")
	}
	args = append(args, onOff(enabled))
	if options.Lifetime != "" {
		args = append(args, string(options.Lifetime))
	}
	_, err := run(ctx, "node", "standby", false, args...)
	return err
}

// NodeMaintenance changes maintenance mode for the named nodes.
func NodeMaintenance(ctx context.Context, enabled bool, nodes ...string) error {
	if len(nodes) == 0 {
		return fmt.Errorf("node maintenance requires at least one node")
	}
	if err := validateIdentifiers(nodes...); err != nil {
		return err
	}
	// Older crmsh releases do not support the maintenance on/off arguments.
	value := "false"
	if enabled {
		value = "true"
	}
	for _, node := range nodes {
		if _, err := NodeAttribute(ctx, node, AttributeChange{Action: AttributeSet, Name: "maintenance", Value: &value}); err != nil {
			return err
		}
	}
	return nil
}

// NodeFence requests fencing of a named node. The caller must obtain confirmation.
func NodeFence(ctx context.Context, node string) error {
	if err := validateIdentifiers(node); err != nil {
		return err
	}
	_, err := run(ctx, "node", "fence", true, node)
	return err
}

// NodeClearstate clears cluster state for a named node. The caller must obtain confirmation.
func NodeClearstate(ctx context.Context, node string) error {
	if err := validateIdentifiers(node); err != nil {
		return err
	}
	_, err := run(ctx, "node", "clearstate", true, node)
	return err
}

// NodeAttribute reads or changes a node attribute.
func NodeAttribute(ctx context.Context, node string, change AttributeChange) (string, error) {
	return changeAttribute(ctx, "node", "attribute", node, change)
}

// NodeStatusAttr reads or changes an attribute in the CIB status section.
func NodeStatusAttr(ctx context.Context, node string, change AttributeChange) (string, error) {
	return changeAttribute(ctx, "node", "status-attr", node, change)
}

// NodeUtilization reads or changes a node utilization attribute.
func NodeUtilization(ctx context.Context, node string, change AttributeChange) (string, error) {
	return changeAttribute(ctx, "node", "utilization", node, change)
}
