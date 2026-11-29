package crmsh

import (
	"context"
	"fmt"
	"io"
	"os/exec"
	"strings"
)

// AttributeAction selects a crmsh attribute subcommand.
type AttributeAction string

const (
	AttributeShow    AttributeAction = "show"
	AttributeSet     AttributeAction = "set"
	AttributeDelete  AttributeAction = "delete"
	AttributeStash   AttributeAction = "stash"
	AttributeUnstash AttributeAction = "unstash"
	AttributeCheck   AttributeAction = "check"
)

// AttributeChange identifies an attribute and its operation. Value is required
// for AttributeSet, including when setting an empty string.
type AttributeChange struct {
	Action AttributeAction
	Name   string
	Value  *string
}

// ResourceParam reads or changes a resource instance parameter.
func ResourceParam(ctx context.Context, resourceID string, change AttributeChange) (string, error) {
	return resourceAttribute(ctx, "param", resourceID, change)
}

// ResourceMeta reads or changes a resource meta attribute.
func ResourceMeta(ctx context.Context, resourceID string, change AttributeChange) (string, error) {
	return resourceAttribute(ctx, "meta", resourceID, change)
}

// ResourceUtilization reads or changes a resource utilization attribute.
func ResourceUtilization(ctx context.Context, resourceID string, change AttributeChange) (string, error) {
	return resourceAttribute(ctx, "utilization", resourceID, change)
}

// ResourceSecret manages a resource secret. Show returns the secret itself.
func ResourceSecret(ctx context.Context, resourceID string, change AttributeChange) (string, error) {
	return resourceAttribute(ctx, "secret", resourceID, change)
}

func resourceAttribute(ctx context.Context, action, resourceID string, change AttributeChange) (string, error) {
	return changeAttribute(ctx, "resource", action, resourceID, change)
}

func changeAttribute(ctx context.Context, group, action, target string, change AttributeChange) (string, error) {
	if err := validateIdentifiers(target, change.Name); err != nil {
		return "", err
	}

	args := []string{target, string(change.Action), change.Name}
	switch change.Action {
	case AttributeSet:
		if change.Value == nil {
			return "", fmt.Errorf("attribute set requires a value")
		}
		if strings.ContainsRune(*change.Value, '\'') {
			return "", fmt.Errorf("crmsh attribute values cannot contain a single quote")
		}
		args = append(args, *change.Value)
	case AttributeShow, AttributeDelete:
	case AttributeStash, AttributeUnstash, AttributeCheck:
		if action != "secret" {
			return "", fmt.Errorf("attribute action %q requires the secret command", change.Action)
		}
	default:
		return "", fmt.Errorf("invalid attribute action %q", change.Action)
	}

	if change.Action != AttributeSet && change.Value != nil {
		return "", fmt.Errorf("attribute action %q does not take a value", change.Action)
	}
	if action == "secret" {
		// Use the same helper as crmsh without writing the secret to its command log.
		if target == "." || target == ".." || change.Name == "." || change.Name == ".." {
			return "", fmt.Errorf("invalid secret resource or parameter name")
		}
		subcommand := string(change.Action)
		if change.Action == AttributeShow {
			subcommand = "get"
		}
		secretArgs := []string{subcommand, target, change.Name}
		if change.Value != nil {
			secretArgs = append(secretArgs, *change.Value)
		}
		cmd := exec.CommandContext(ctx, "/usr/sbin/cibsecret", secretArgs...)
		cmd.Stderr = io.Discard
		return commandOutput(ctx, cmd, "crm resource secret "+subcommand)
	}
	return run(ctx, group, action, false, args...)
}

// FailcountOptions selects a failcount operation for a node. Value is a
// non-negative integer or INFINITY for AttributeSet. Interval is in seconds.
type FailcountOptions struct {
	Action    AttributeAction
	Node      string
	Value     string
	Operation string
	Interval  *uint
}

// ResourceFailcount reads, sets, or deletes a resource failure count.
func ResourceFailcount(ctx context.Context, resourceID string, options FailcountOptions) (string, error) {
	if err := validateIdentifiers(resourceID, options.Node); err != nil {
		return "", err
	}
	args := []string{resourceID, string(options.Action), options.Node}
	switch options.Action {
	case AttributeSet:
		if options.Value != "INFINITY" && (options.Value == "" || strings.Trim(options.Value, "0123456789") != "") {
			return "", fmt.Errorf("failcount value must be a non-negative integer or INFINITY")
		}
		args = append(args, options.Value)
		if options.Operation != "" {
			if err := validateIdentifiers(options.Operation); err != nil {
				return "", err
			}
			args = append(args, options.Operation)
		}
		if options.Interval != nil {
			if options.Operation == "" {
				return "", fmt.Errorf("a failcount interval requires an operation")
			}
			args = append(args, fmt.Sprint(*options.Interval))
		}
	case AttributeShow, AttributeDelete:
		if options.Value != "" || options.Operation != "" || options.Interval != nil {
			return "", fmt.Errorf("failcount %s takes only a resource and node", options.Action)
		}
	default:
		return "", fmt.Errorf("invalid failcount action %q", options.Action)
	}

	return run(ctx, "resource", "failcount", false, args...)
}
