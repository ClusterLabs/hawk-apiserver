package api

import (
	"context"
	"errors"
	"os/exec"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

func (b *batchBackend) crmshRunner(live bool) crmsh.Runner {
	return func(ctx context.Context, name string, args []string, input string) ([]byte, error) {
		return b.run(ctx, live, name, args, input)
	}
}

func loggedCrmCommand(ctx context.Context, path string, args ...string) *exec.Cmd {
	recordClusterCommand(path, args, "", false)
	return crmsh.Command(ctx, path, args...)
}

func crmOperationContext(ctx context.Context) context.Context {
	return crmsh.WithCommandLogger(ctx, func(args []string) {
		recordClusterCommand("/usr/sbin/crm", args, "", false)
	})
}

func crmErrorText(err error) string {
	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) {
		return string(exitErr.Stderr)
	}
	return err.Error()
}
