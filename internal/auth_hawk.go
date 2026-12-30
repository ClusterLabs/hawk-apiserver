package internal

import (
	"context"
	"os"
	"os/exec"
	"strings"
	"sync"
	"time"
)

// Select the installed helper once, safely across concurrent login requests.
// Restart the server after moving the helper to a different directory.
var passwordHelper = sync.OnceValues(func() (string, error) {
	helper := "/usr/libexec/hawk-apiserver_chkpwd"
	if _, err := os.Stat(helper); os.IsNotExist(err) {
		helper = "/usr/sbin/hawk-apiserver_chkpwd"
	} else if err != nil {
		return "", err
	}
	return helper, nil
})

// AuthenticatePassword uses the existing privileged PAM helper directly. The
// password travels through stdin, never argv, a shell, or the Rails process.
func AuthenticatePassword(ctx context.Context, username, password string) error {
	helper, err := passwordHelper()
	if err != nil {
		return err
	}
	return authenticatePasswordUsing(ctx, helper, username, password)
}

func authenticatePasswordUsing(ctx context.Context, helper, username, password string) error {
	ctx, cancel := context.WithTimeout(ctx, 15*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, helper, username)
	cmd.Stdin = strings.NewReader(password)
	return cmd.Run()
}
