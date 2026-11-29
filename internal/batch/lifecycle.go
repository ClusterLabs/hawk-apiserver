package batch

import (
	"context"
	"os"
	"path/filepath"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

// Runner executes a command against the live CIB or the selected shadow.
type Runner func(ctx context.Context, live bool, name string, args []string, input string) ([]byte, error)

// Exists reports whether the shadow CIB file exists.
func (target Target) Exists() (bool, error) {
	_, err := os.Stat(filepath.Join(target.ShadowDirectory, "shadow."+target.ID))
	if os.IsNotExist(err) {
		return false, nil
	}
	return err == nil, err
}

func (run Runner) CreateShadow(ctx context.Context, id string) error {
	_, err := run(ctx, true, "crm_shadow", []string{"-b", "-f", "-c", id}, "")
	return err
}

func (run Runner) DeleteShadow(ctx context.Context, id string) error {
	_, err := run(ctx, false, "crm_shadow", []string{"-b", "-f", "-D", id}, "")
	return err
}

func (run Runner) ShowConfiguration(ctx context.Context, live bool) ([]byte, error) {
	return run.crmsh(live).Execute(ctx, []string{"-D", "plain", "configure", "show"}, "")
}

func (run Runner) VerifyShadow(ctx context.Context) error {
	_, err := run.crmsh(false).Execute(ctx, []string{"-F", "configure", "verify"}, "")
	return err
}

// CommitShadow applies the shadow configuration to the live CIB.
func (run Runner) CommitShadow(ctx context.Context, id string) error {
	_, err := run.crmsh(false).Execute(ctx, []string{"-F", "-f", "-", "configure"}, "cib commit "+id+"\n")
	return err
}

func (run Runner) crmsh(live bool) crmsh.Runner {
	return func(ctx context.Context, name string, args []string, input string) ([]byte, error) {
		return run(ctx, live, name, args, input)
	}
}
