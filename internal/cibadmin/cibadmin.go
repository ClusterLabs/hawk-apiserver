// Package cibadmin provides XML operations on Pacemaker's CIB.
package cibadmin

import (
	"context"
	"os/exec"
	"strings"
)

// Runner executes a command against the CIB selected by the caller. A runner
// can set the shadow environment, credentials, or command logging as needed.
type Runner func(ctx context.Context, name string, args []string, input string) ([]byte, error)

// CommandRunner uses path to execute CIB operations with the current environment.
// When combined is true, it returns stdout and stderr in the same buffer.
func CommandRunner(path string, combined bool) Runner {
	return func(ctx context.Context, _ string, args []string, input string) ([]byte, error) {
		cmd := exec.CommandContext(ctx, path, args...)
		if input != "" {
			cmd.Stdin = strings.NewReader(input)
		}
		if combined {
			return cmd.CombinedOutput()
		}
		return cmd.Output()
	}
}

// Check verifies that a full CIB query succeeds while discarding its output.
func Check(ctx context.Context, path string) error {
	run := Runner(func(ctx context.Context, _ string, args []string, _ string) ([]byte, error) {
		return nil, exec.CommandContext(ctx, path, args...).Run()
	})
	_, err := run.Query(ctx)
	return err
}

func (run Runner) Query(ctx context.Context) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"-Ql"}, "")
}

func (run Runner) QueryXPath(ctx context.Context, xpath string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"-Q", "--xpath", xpath}, "")
}

func (run Runner) ModifyXPath(ctx context.Context, xpath, xml string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"--modify", "--xpath", xpath, "--xml-text", xml}, "")
}

func (run Runner) DeleteXPath(ctx context.Context, xpath string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"--delete", "--xpath", xpath}, "")
}

func (run Runner) ReplaceXPath(ctx context.Context, xpath, xml string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"--replace", "--xpath", xpath, "--xml-text", xml}, "")
}

// ReplaceXPathFromStdin replaces the selected subtree using XML on stdin.
func (run Runner) ReplaceXPathFromStdin(ctx context.Context, xpath, xml string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"-p", "--replace", "--xpath", xpath}, xml)
}

func (run Runner) ReplaceStatus(ctx context.Context, xml string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"-p", "--replace", "--scope", "status"}, xml)
}

func (run Runner) Replace(ctx context.Context, xml string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"-p", "--replace"}, xml)
}

func (run Runner) ModifyOrCreate(ctx context.Context, xml string) ([]byte, error) {
	return run(ctx, "cibadmin", []string{"-p", "-c", "--modify"}, xml)
}
