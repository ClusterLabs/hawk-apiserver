package crmsh

import (
	"context"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestConfigureVirtualIP(t *testing.T) {
	for _, verifyFails := range []bool{false, true} {
		var calls []string
		run := func(_ context.Context, operation string, params ScriptParams) ([]byte, error) {
			calls = append(calls, operation)
			if operation == "show" {
				return []byte(`{"steps":[{"parameters":[{"name":"id","required":true,"type":"resource"},{"name":"ip","required":true},{"name":"cidr_netmask","type":"integer"}]}]}`), nil
			}
			require.Equal(t, ScriptParams{"id": "vip", "ip": "192.0.2.10", "cidr_netmask": "24"}, params)
			if verifyFails {
				return []byte(`{"error":"verification failed"}`), nil
			}
			return []byte(`{"shortdesc":"Configure resource","rc":true}`), nil
		}
		result, err := ConfigureVirtualIP(context.Background(), run, VirtualIP{ID: "vip", IP: "192.0.2.10", CIDRNetmask: "24"})
		require.NoError(t, err)
		if verifyFails {
			require.NotEmpty(t, result.Errors)
			require.Equal(t, []string{"show", "verify"}, calls)
		} else {
			require.Empty(t, result.Errors)
			require.Len(t, result.Actions, 1)
			require.Equal(t, []string{"show", "verify", "run"}, calls)
		}
	}
}

func TestConfigureVirtualIPValidatesBeforeExecution(t *testing.T) {
	result, err := ConfigureVirtualIP(context.Background(), func(_ context.Context, op string, _ ScriptParams) ([]byte, error) {
		require.Equal(t, "show", op)
		return []byte(`{"steps":[{"parameters":[{"name":"id","required":true}]}]}`), nil
	}, VirtualIP{})
	require.ErrorIs(t, err, ErrInvalidResourceDefinition)
	require.Empty(t, result.Actions)
}
