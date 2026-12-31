package crmsh

import "context"

// VerifyHealthAndConfiguration collects cluster information and runs crmsh's
// health checks. Report warnings are returned as output, not interpreted as
// execution failures. The runner supplies credentials and command logging.
func VerifyHealthAndConfiguration(ctx context.Context, run func(context.Context, string) ([]byte, error)) ScriptResult {
	return ApplyScript(ctx, ScriptParams{}, func(ctx context.Context, operation string, _ ScriptParams) ([]byte, error) {
		return run(ctx, operation)
	}, "Health check")
}
