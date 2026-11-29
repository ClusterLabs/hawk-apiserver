// Package crmsh provides Go operations for the crmsh command line.
package crmsh

import (
	"context"
	"errors"
	"fmt"
	"os/exec"
	"regexp"
	"strings"
)

var identifierPattern = regexp.MustCompile(`^[a-zA-Z0-9_:.#@+][a-zA-Z0-9_:.#@+-]*$`)

func validateIdentifiers(ids ...string) error {
	for _, id := range ids {
		if !identifierPattern.MatchString(id) {
			return fmt.Errorf("invalid crmsh identifier %q", id)
		}
	}
	return nil
}

// run passes arguments through crmsh's own shlex parser. crmsh joins argv
// before parsing, so exec.CommandContext alone does not preserve boundaries.
func run(ctx context.Context, group, action string, force bool, args ...string) (string, error) {
	argv := []string{"-D", "plain", "-o", "core.add_quotes=no"}
	if force {
		argv = append(argv, "--force")
	}
	argv = append(argv, group, action)
	for _, arg := range args {
		if strings.ContainsAny(arg, "\x00\r\n") {
			return "", fmt.Errorf("crm %s %s: invalid argument", group, action)
		}
		argv = append(argv, "'"+strings.ReplaceAll(arg, "'", `'"'"'`)+"'")
	}

	if log, ok := ctx.Value(commandLoggerKey{}).(func([]string)); ok {
		log(argv)
	}
	return commandOutput(ctx, Command(ctx, "/usr/sbin/crm", argv...), "crm "+group+" "+action)
}

func commandOutput(ctx context.Context, cmd *exec.Cmd, operation string) (string, error) {
	output, err := cmd.Output()
	if err != nil {
		if ctx.Err() != nil {
			err = ctx.Err()
		}
		var exitErr *exec.ExitError
		if errors.As(err, &exitErr) && len(exitErr.Stderr) > 0 {
			return "", fmt.Errorf("%s: %w: %s", operation, err, strings.TrimSpace(string(exitErr.Stderr)))
		}
		return "", fmt.Errorf("%s: %w", operation, err)
	}
	return string(output), nil
}

func onOff(enabled bool) string {
	if enabled {
		return "on"
	}
	return "off"
}
