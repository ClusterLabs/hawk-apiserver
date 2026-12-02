package crmsh

import (
	"context"
	"fmt"
	"regexp"
)

// ResourceStart requests that Pacemaker start one or more resources.
func ResourceStart(ctx context.Context, resourceIDs ...string) error {
	return changeResources(ctx, "start", resourceIDs...)
}

// ResourceStop requests that Pacemaker stop one or more resources.
func ResourceStop(ctx context.Context, resourceIDs ...string) error {
	return changeResources(ctx, "stop", resourceIDs...)
}

// ResourceRestart requests that Pacemaker restart one or more resources.
func ResourceRestart(ctx context.Context, resourceIDs ...string) error {
	return changeResources(ctx, "restart", resourceIDs...)
}

// ResourcePromote requests promotion of a promotable clone.
func ResourcePromote(ctx context.Context, resourceID string) error {
	return changeResources(ctx, "promote", resourceID)
}

// ResourceDemote requests demotion of a promotable clone.
func ResourceDemote(ctx context.Context, resourceID string) error {
	return changeResources(ctx, "demote", resourceID)
}

// ResourceManage enables Pacemaker management of a resource.
func ResourceManage(ctx context.Context, resourceID string) error {
	return changeResources(ctx, "manage", resourceID)
}

// ResourceUnmanage disables Pacemaker management of a resource.
func ResourceUnmanage(ctx context.Context, resourceID string) error {
	return changeResources(ctx, "unmanage", resourceID)
}

// ResourceClear removes placement constraints created by move or ban.
func ResourceClear(ctx context.Context, resourceID string) error {
	return changeResources(ctx, "clear", resourceID)
}

func changeResources(ctx context.Context, action string, resourceIDs ...string) error {
	if len(resourceIDs) == 0 {
		return fmt.Errorf("crm resource %s: at least one resource ID is required", action)
	}
	if err := validateIdentifiers(resourceIDs...); err != nil {
		return err
	}
	_, err := run(ctx, "resource", action, true, resourceIDs...)
	return err
}

// ResourceMaintenance sets the resource's maintenance state.
func ResourceMaintenance(ctx context.Context, resourceID string, enabled bool) error {
	if err := validateIdentifiers(resourceID); err != nil {
		return err
	}
	_, err := run(ctx, "resource", "maintenance", false, resourceID, onOff(enabled))
	return err
}

// ResourceStatus returns crmsh status output for the selected resources, or all resources.
func ResourceStatus(ctx context.Context, resourceIDs ...string) (string, error) {
	if err := validateIdentifiers(resourceIDs...); err != nil {
		return "", err
	}
	return run(ctx, "resource", "status", false, resourceIDs...)
}

// ResourceLocate reports where the selected resources are running.
func ResourceLocate(ctx context.Context, resourceIDs ...string) (string, error) {
	if len(resourceIDs) == 0 {
		return "", fmt.Errorf("crm resource locate: at least one resource ID is required")
	}
	if err := validateIdentifiers(resourceIDs...); err != nil {
		return "", err
	}
	return run(ctx, "resource", "locate", false, resourceIDs...)
}

// ResourceConstraints reports constraints associated with a resource.
func ResourceConstraints(ctx context.Context, resourceID string) (string, error) {
	if err := validateIdentifiers(resourceID); err != nil {
		return "", err
	}
	return run(ctx, "resource", "constraints", false, resourceID)
}

// ResourceScores reports placement scores.
func ResourceScores(ctx context.Context) (string, error) {
	return run(ctx, "resource", "scores", false)
}

// ResourceSelection optionally scopes a resource operation to a resource and node.
type ResourceSelection struct {
	ResourceID string
	Node       string
}

func (selection ResourceSelection) args() ([]string, error) {
	var args []string
	if selection.ResourceID != "" {
		args = append(args, selection.ResourceID)
	}
	if selection.Node != "" {
		args = append(args, selection.Node)
	}
	if err := validateIdentifiers(args...); err != nil {
		return nil, err
	}
	return args, nil
}

// ResourceOperations reports resource operations for the selection.
func ResourceOperations(ctx context.Context, selection ResourceSelection) (string, error) {
	if selection.ResourceID == "" && selection.Node != "" {
		return "", fmt.Errorf("a node filter requires a resource ID")
	}
	args, err := selection.args()
	if err != nil {
		return "", err
	}
	return run(ctx, "resource", "operations", false, args...)
}

// ResourceCleanup clears failure history for the selection.
func ResourceCleanup(ctx context.Context, selection ResourceSelection, force bool) error {
	return refreshResources(ctx, "cleanup", selection, force)
}

// ResourceRefresh clears resource history and requests a reprobe for the selection.
func ResourceRefresh(ctx context.Context, selection ResourceSelection, force bool) error {
	return refreshResources(ctx, "refresh", selection, force)
}

func refreshResources(ctx context.Context, action string, selection ResourceSelection, force bool) error {
	args, err := selection.args()
	if err != nil {
		return err
	}
	for _, arg := range args {
		if arg == "force" {
			return fmt.Errorf("crm resource %s: target conflicts with the force argument", action)
		}
	}
	if selection.ResourceID == "" && selection.Node != "" {
		args = append([]string{""}, args...)
	}
	if force {
		// Preserve the optional argument slots before the command's force flag.
		for len(args) < 2 {
			args = append(args, "")
		}
		args = append(args, "force")
	}
	_, err = run(ctx, "resource", action, false, args...)
	return err
}

var placementLifetimePattern = regexp.MustCompile(`^(P[0-9T][A-Za-z0-9.+:-]*|[0-9][0-9TtZz.+:-]*[:-][0-9TtZz.+:-]*|reboot|forever)$`)

// PlacementOptions controls the destination, constraint lifetime, and force flag.
type PlacementOptions struct {
	Node     string
	Lifetime string
	Force    bool
}

// ResourceMove requests relocation of a resource.
func ResourceMove(ctx context.Context, resourceID string, options PlacementOptions) error {
	if options.Node == "" && !options.Force {
		return fmt.Errorf("crm resource move: a destination node or force is required")
	}
	return changePlacement(ctx, "move", resourceID, options)
}

// ResourceBan prevents a resource from running on the selected node.
func ResourceBan(ctx context.Context, resourceID string, options PlacementOptions) error {
	return changePlacement(ctx, "ban", resourceID, options)
}

func changePlacement(ctx context.Context, action, resourceID string, options PlacementOptions) error {
	if err := validateIdentifiers(resourceID); err != nil {
		return err
	}
	if options.Lifetime != "" && !placementLifetimePattern.MatchString(options.Lifetime) {
		return fmt.Errorf("invalid placement lifetime %q", options.Lifetime)
	}

	args := []string{resourceID}
	if options.Node != "" {
		if err := validateIdentifiers(options.Node); err != nil {
			return err
		}
		if options.Node == "force" {
			return fmt.Errorf("placement node conflicts with the force argument")
		}
		// With two positional arguments crmsh verifies the destination before
		// changing placement. An empty lifetime keeps the default lifetime.
		args = append(args, options.Node, options.Lifetime)
	} else if options.Lifetime != "" {
		args = append(args, options.Lifetime)
	}
	_, err := run(ctx, "resource", action, options.Force, args...)
	return err
}

// TraceOptions selects a resource action, interval, and optional log directory.
type TraceOptions struct {
	Operation string
	Interval  string
	Directory string
}

// ResourceTrace enables resource agent tracing.
func ResourceTrace(ctx context.Context, resourceID string, options TraceOptions) error {
	if options.Directory != "" && options.Directory[0] != '/' {
		return fmt.Errorf("crm resource trace: log directory must be absolute")
	}
	args, err := traceArgs(resourceID, options.Operation, options.Interval)
	if err != nil {
		return err
	}
	if options.Directory != "" {
		args = append(args, options.Directory)
	}
	_, err = run(ctx, "resource", "trace", false, args...)
	return err
}

// ResourceUntrace disables resource agent tracing.
func ResourceUntrace(ctx context.Context, resourceID, operation, interval string) error {
	args, err := traceArgs(resourceID, operation, interval)
	if err != nil {
		return err
	}
	_, err = run(ctx, "resource", "untrace", false, args...)
	return err
}

func traceArgs(resourceID, operation, interval string) ([]string, error) {
	args := []string{resourceID}
	if operation != "" {
		args = append(args, operation)
	}
	if interval != "" {
		if operation == "" {
			return nil, fmt.Errorf("a trace interval requires an operation")
		}
		args = append(args, interval)
	}
	return args, validateIdentifiers(args...)
}
