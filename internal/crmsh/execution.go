package crmsh

import (
	"context"
	"os/exec"
)

// Runner executes crm with the credentials and environment selected by its caller.
type Runner func(context.Context, string, []string, string) ([]byte, error)

// Execute runs arguments assembled by an existing crmsh workflow.
func (run Runner) Execute(ctx context.Context, args []string, input string) ([]byte, error) {
	return run(ctx, "crm", args, input)
}

// StatusXML reads Pacemaker status as XML.
func (run Runner) StatusXML(ctx context.Context) ([]byte, error) {
	return run.Execute(ctx, []string{"status", "--as-xml"}, "")
}

// LoadUpdate applies crm configure statements from stdin.
func (run Runner) LoadUpdate(ctx context.Context, input string) ([]byte, error) {
	return run.Execute(ctx, []string{"-F", "configure", "load", "update", "-"}, input)
}

// Configure runs crm configure statements from stdin.
func (run Runner) Configure(ctx context.Context, input string) ([]byte, error) {
	return run.Execute(ctx, []string{"configure"}, input)
}

// Command constructs a crm process for workflows that manage its lifecycle or streams.
func Command(ctx context.Context, path string, args ...string) *exec.Cmd {
	return exec.CommandContext(ctx, path, args...)
}

type commandLoggerKey struct{}

// WithCommandLogger sets a logger for typed crmsh operations.
func WithCommandLogger(ctx context.Context, log func([]string)) context.Context {
	return context.WithValue(ctx, commandLoggerKey{}, log)
}

// CopyClusterFile distributes a file using crm cluster copy.
func CopyClusterFile(ctx context.Context, path string) ([]byte, error) {
	return Command(ctx, "/usr/sbin/crm", "cluster", "copy", path).CombinedOutput()
}
