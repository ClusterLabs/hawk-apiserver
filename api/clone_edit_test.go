package api

import (
	"context"
	"net/http/httptest"
	"os"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestCloneEditTemplateScopes(t *testing.T) {
	cwd, err := os.Getwd()
	require.NoError(t, err)
	require.NoError(t, os.Chdir(".."))
	defer os.Chdir(cwd)
	for _, base := range []string{"/cib/live", batchBase} {
		response := httptest.NewRecorder()
		serveCloneEdit(response, httptest.NewRequest("GET", base+"/clones/c1/edit?flash=created", nil), func() (CIB, error) {
			var cib CIB
			cib.Configuration.Clones = []Clone{{ID: "c1", Primitives: []Primitive{{ID: "p1"}}}}
			return cib, nil
		})
		require.Equal(t, 200, response.Code)
		require.Contains(t, response.Body.String(), "Clone created successfully")
		require.Contains(t, response.Body.String(), `value="p1"`)
		require.Contains(t, response.Body.String(), `href="`+base+`/config/edit"`)
		api := "/api/cib"
		if base == batchBase {
			api = batchAPI
			require.Contains(t, response.Body.String(), "batch.js")
		}
		require.Contains(t, response.Body.String(), `submit-api="`+api+`/clone/meta-attributes/submit"`)
	}
}

func TestBatchCloneMetadata(t *testing.T) {
	backend, calls := batchTestBackend(t)
	original := backend.run
	backend.run = func(ctx context.Context, live bool, name string, args []string, input string) ([]byte, error) {
		out, err := original(ctx, live, name, args, input)
		if name == "cibadmin" && len(args) > 0 && args[0] == "-Q" {
			return []byte(`<clone id="c1"><meta_attributes id="c1-meta"><nvpair id="role" name="target-role" value="Stopped"/></meta_attributes><primitive id="p1" class="ocf" provider="pacemaker" type="Dummy"/></clone>`), nil
		}
		return out, err
	}
	response := batchTestRequest(backend, "POST", "clone/meta-attributes/fetch", `{"ResourceID":"c1"}`)
	require.Equal(t, 200, response.Code, response.Body.String())
	require.Contains(t, response.Body.String(), "Stopped")
	response = batchTestRequest(backend, "POST", "clone/meta-attributes/submit", `{"id":"c1","meta_attributes":{"nvpair":[{"name":"target-role","value":"Started"}]}}`)
	require.Equal(t, 200, response.Code, response.Body.String())
	last := (*calls)[len(*calls)-1]
	require.Equal(t, "--replace", last.args[0])
	require.Contains(t, last.args[len(last.args)-1], `<clone id="c1">`)
	require.Contains(t, last.args[len(last.args)-1], `value="Started"`)
	require.Contains(t, last.args[len(last.args)-1], `id="p1"`)
	for _, call := range *calls {
		require.False(t, call.live)
	}
}
