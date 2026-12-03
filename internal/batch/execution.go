// Package batch implements Pacemaker shadow CIB operations and simulation.
package batch

import (
	"bytes"
	"context"
	"fmt"
	"os"
	"os/exec"
	"os/user"
	"strconv"
	"strings"
	"syscall"
)

// Target identifies a shadow CIB and the account used to work with it.
type Target struct {
	ID              string
	ShadowDirectory string
}

// CommandLogger records a batch or live command before it runs.
type CommandLogger func(name string, args []string, input string, batchMode bool)

// Environment selection belongs to a subprocess, never to the Go server.
// Explicit live reads and shadow creation are separate from all staged writes.
func (target Target) Environment(parent []string, live bool) []string {
	env := make([]string, 0, len(parent)+2)
	for _, value := range parent {
		name := strings.SplitN(value, "=", 2)[0]
		if name != "CIB_shadow" && name != "CIB_file" && name != "CIB_shadow_dir" {
			env = append(env, value)
		}
	}
	env = append(env, "CIB_shadow_dir="+target.ShadowDirectory)
	if !live {
		env = append(env, "CIB_shadow="+target.ID)
	}
	return env
}

// Keep the batch CIB owned by hacluster, including when a development server
// runs as root, so normal service execution can continue editing it.
func (target Target) Credential() (*syscall.Credential, error) {
	if os.Geteuid() != 0 {
		return nil, nil
	}
	account, err := user.Lookup(target.ID)
	if err != nil {
		return nil, err
	}
	uid, err := strconv.ParseUint(account.Uid, 10, 32)
	if err != nil {
		return nil, err
	}
	gid, err := strconv.ParseUint(account.Gid, 10, 32)
	if err != nil {
		return nil, err
	}
	return &syscall.Credential{Uid: uint32(uid), Gid: uint32(gid), Groups: []uint32{uint32(gid)}}, nil
}

func (target Target) PreparePath(directory string) error {
	credential, err := target.Credential()
	if err != nil {
		return err
	}
	if credential != nil {
		return os.Chown(directory, int(credential.Uid), int(credential.Gid))
	}
	return nil
}

func (target Target) Run(ctx context.Context, live bool, name string, args []string, input string, log CommandLogger) ([]byte, error) {
	cmd := exec.CommandContext(ctx, name, args...)
	credential, err := target.Credential()
	if err != nil {
		return nil, err
	}
	cmd.Env = target.Environment(os.Environ(), live)
	// File-based simulation must not inherit CIB_shadow: Pacemaker can otherwise
	// update the shadow while saving the old status to --save-output.
	if name == "crm_simulate" {
		for _, arg := range args {
			if arg == "--xml-file" {
				cmd.Env = target.Environment(os.Environ(), true)
				break
			}
		}
	}
	cmd.Dir = "/"
	if credential != nil {
		cmd.SysProcAttr = &syscall.SysProcAttr{Credential: credential}
		account, err := user.Lookup(target.ID)
		if err != nil {
			return nil, err
		}
		env := make([]string, 0, len(cmd.Env)+1)
		for _, entry := range cmd.Env {
			key := strings.SplitN(entry, "=", 2)[0]
			if key != "HOME" && key != "XDG_CONFIG_HOME" && key != "XDG_CACHE_HOME" && key != "XDG_DATA_HOME" {
				env = append(env, entry)
			}
		}
		cmd.Env = append(env, "HOME="+account.HomeDir)
	}
	if log != nil {
		log(name, args, input, !live)
	}
	cmd.Stdin = strings.NewReader(input)
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	out, err := cmd.Output()
	// Ruby treats crm_simulate's nonzero exit as an error only with stderr.
	if err != nil && !(name == "crm_simulate" && stderr.Len() == 0 && len(out) > 0) {
		return out, fmt.Errorf("%s: %w: %s", name, err, strings.TrimSpace(stderr.String()))
	}
	return out, nil
}
