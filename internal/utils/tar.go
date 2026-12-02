// Package utils contains adapters for supporting command-line tools.
package utils

import (
	"context"
	"os/exec"
)

// CheckTarArchive checks that tar can list an archive without extracting it.
func CheckTarArchive(ctx context.Context, path string) error {
	return exec.CommandContext(ctx, "tar", "-tf", path).Run()
}
