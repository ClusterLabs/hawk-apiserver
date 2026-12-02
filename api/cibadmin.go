package api

import (
	"context"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
)

// loggedCIBAdmin preserves the command log for the direct API call sites.
func loggedCIBAdmin(combined bool) cibadmin.Runner {
	execute := cibadmin.CommandRunner("cibadmin", combined)
	return func(ctx context.Context, name string, args []string, input string) ([]byte, error) {
		recordClusterCommand(name, args, input, false)
		return execute(ctx, name, args, input)
	}
}

func (b *batchBackend) cibAdmin(live bool) cibadmin.Runner {
	return func(ctx context.Context, name string, args []string, input string) ([]byte, error) {
		return b.run(ctx, live, name, args, input)
	}
}
