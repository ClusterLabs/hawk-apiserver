package api

import (
	"context"
	"fmt"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestMCPVirtualIPWizard(t *testing.T) {
	for _, scenario := range []string{"success", "verify failure", "run failure", "missing results", "load failure"} {
		t.Run(scenario, func(t *testing.T) {
			var calls []string
			run := func(_ context.Context, op string, params wizardParams) ([]byte, error) {
				calls = append(calls, op)
				if op == "show" {
					if scenario == "load failure" {
						return nil, fmt.Errorf("unavailable")
					}
					return []byte(virtualIPFixture), nil
				}
				require.Equal(t, wizardParams{"id": "vip", "ip": "192.0.2.10", "cidr_netmask": "24", "nic": "eth0"}, params)
				if scenario == "verify failure" && op == "verify" || scenario == "run failure" && op == "run" {
					return []byte(`{"error":"rejected"}`), nil
				}
				if scenario == "missing results" && op == "run" {
					return nil, nil
				}
				return []byte(`{"shortdesc":"Configure cluster resources","rc":true}`), nil
			}
			w := httptest.NewRecorder()
			serveMCPVirtualIPWizard(w, httptest.NewRequest("POST", "/", strings.NewReader(`{"id":"vip","ip":"192.0.2.10","cidr_netmask":"24","nic":"eth0"}`)), run)
			switch scenario {
			case "success":
				require.Equal(t, 200, w.Code, w.Body.String())
				require.Contains(t, w.Body.String(), `"status":"ok"`)
				require.Contains(t, w.Body.String(), `"id":"vip"`)
				require.Equal(t, []string{"show", "verify", "run"}, calls)
			case "verify failure":
				require.Equal(t, 422, w.Code)
				require.Equal(t, []string{"show", "verify"}, calls)
			case "load failure":
				require.Equal(t, 500, w.Code)
				require.Equal(t, []string{"show"}, calls)
			default:
				require.Equal(t, 422, w.Code)
			}
		})
	}
}

func TestMCPVirtualIPWizardRejectsInvalidInput(t *testing.T) {
	for _, body := range []string{`{`, `{} {}`, `{"id":"vip","ip":"192.0.2.10","unknown":true}`, `{"id":"vip"}`, `{"ip":"192.0.2.10"}`, `{"id":"vip","ip":"192.0.2.10","cidr_netmask":"abc"}`} {
		w := httptest.NewRecorder()
		serveMCPVirtualIPWizard(w, httptest.NewRequest("POST", "/", strings.NewReader(body)), func(_ context.Context, op string, _ wizardParams) ([]byte, error) {
			require.Equal(t, "show", op, "invalid inputs must not verify or apply")
			return []byte(virtualIPFixture), nil
		})
		require.Equal(t, 400, w.Code, body)
	}
	w := httptest.NewRecorder()
	serveMCPVirtualIPWizard(w, httptest.NewRequest("GET", "/", nil), nil)
	require.Equal(t, 405, w.Code)
}
