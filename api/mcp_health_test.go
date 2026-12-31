package api

import (
	"context"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestMCPVerifyHealth(t *testing.T) {
	for _, fail := range []bool{false, true} {
		var calls []string
		w := httptest.NewRecorder()
		serveMCPVerifyHealth(w, httptest.NewRequest("POST", "/", strings.NewReader("{}")), func(_ context.Context, op string) ([]byte, error) {
			calls = append(calls, op)
			if fail {
				return []byte(`{"error":"verification failed"}`), nil
			}
			return []byte(`{"shortdesc":"Report cluster state","rc":true,"output":"Cluster warnings may appear here"}`), nil
		})
		if fail {
			require.Equal(t, 422, w.Code)
			require.Equal(t, []string{"verify"}, calls)
		} else {
			require.Equal(t, 200, w.Code)
			require.Contains(t, w.Body.String(), `"status":"ok"`)
			require.Contains(t, w.Body.String(), "Cluster warnings may appear here")
			require.Equal(t, []string{"verify", "run"}, calls)
		}
	}
	for _, body := range []string{`{"script":"other"}`, `{} {}`, `invalid`} {
		w := httptest.NewRecorder()
		serveMCPVerifyHealth(w, httptest.NewRequest("POST", "/", strings.NewReader(body)), func(context.Context, string) ([]byte, error) { t.Fatal("must not execute"); return nil, nil })
		require.Equal(t, 400, w.Code)
	}
}
