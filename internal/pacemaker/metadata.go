package pacemaker

import (
	"bytes"
	"context"
	"errors"
	"os/exec"
	"strconv"
	"strings"
)

// ResourceMetadata returns the XML metadata for an agent.
func ResourceMetadata(ctx context.Context, agent string) ([]byte, error) {
	return exec.CommandContext(ctx, "crm_resource", "--show-metadata", agent).Output()
}

// FencingMetadata reads the metadata shared by fencing agents.
func FencingMetadata(ctx context.Context) ([]byte, error) {
	var output []byte
	var err error
	for _, path := range []string{
		"/usr/libexec/pacemaker/pacemaker-fenced",
		"/usr/lib/pacemaker/pacemaker-fenced",
	} {
		output, err = exec.CommandContext(ctx, path, "metadata").Output()
		if err == nil {
			return output, nil
		}
	}
	return output, err
}

// FenceHistory returns a node's fencing history or stderr and the command exit code.
func FenceHistory(ctx context.Context, node string) (string, int, error) {
	cmd := exec.CommandContext(ctx, "stonith_admin", "-H", node)
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err == nil {
		return string(output), 0, nil
	}
	exitCode := -1
	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) {
		exitCode = exitErr.ExitCode()
	}
	return stderr.String(), exitCode, err
}

// SupportsACL checks for the legacy ACL feature flag or Pacemaker 2.1 and newer.
func (run Runner) SupportsACL(ctx context.Context) (bool, error) {
	output, err := run(ctx, "pacemakerd", []string{"-F"}, "")
	if err != nil {
		return false, err
	}
	fields := strings.Fields(string(output))
	for _, feature := range fields {
		if feature == "acls" {
			return true, nil
		}
	}
	// Since Pacemaker 2.1.0, ACL support is unconditional and the flag is absent.
	if len(fields) < 2 {
		return false, nil
	}
	version := strings.Split(strings.Split(fields[1], "+")[0], ".")
	if len(version) < 2 {
		return false, nil
	}
	major, majorErr := strconv.Atoi(version[0])
	minor, minorErr := strconv.Atoi(version[1])
	return majorErr == nil && minorErr == nil && (major > 2 || major == 2 && minor >= 1), nil
}
