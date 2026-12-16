package api

import (
	"context"
	"fmt"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
	"github.com/stretchr/testify/require"
)

func TestNodeEditTemplate(t *testing.T) {
	cwd, err := os.Getwd()
	require.NoError(t, err)
	require.NoError(t, os.Chdir(".."))
	defer os.Chdir(cwd)
	for _, base := range []string{"/cib/live", batchBase} {
		t.Run(base, func(t *testing.T) {
			response := httptest.NewRecorder()
			serveNodeEdit(response, httptest.NewRequest("GET", base+"/nodes/1/edit?flash=updated", nil), func() ([]Node, error) {
				return []Node{{ID: "1", Uname: "n1"}}, nil
			})
			require.Equal(t, 200, response.Code)
			html := response.Body.String()
			require.Contains(t, html, "Node updated successfully")
			require.Contains(t, html, `name="node[id]"`)
			require.Contains(t, html, `cib-object="n1"`)
			require.Contains(t, html, `href="`+base+`/config/edit#nodes"`)
			api := "/api/cib/node"
			if base == batchBase {
				api = batchAPI + "/node"
				require.Contains(t, html, "batch.js")
				require.Contains(t, html, "batch-control-bar")
				require.NotContains(t, html, `options-api="/api/cib/node/`)
				require.NotContains(t, html, `submit-api="/api/cib/node/`)
			}
			for _, section := range []string{"attributes", "utilizations"} {
				require.Contains(t, html, `options-api="`+api+`/`+section+`/fetch"`)
				require.Contains(t, html, `submit-api="`+api+`/`+section+`/submit"`)
			}
		})
	}
}

func TestNodeFieldsReplaceSection(t *testing.T) {
	nodes := []Node{{ID: "1", Uname: "n1", Attributes: []Nvpair{{Name: "maintenance", Value: "false"}}, Utilizations: []Nvpair{{Name: "foo", Value: "old"}, {Name: "obsolete", Value: "1"}}}}
	calls := []crmsh.AttributeChange{}
	request := httptest.NewRequest("POST", "/api/cib/node/utilizations/submit", strings.NewReader(`{"CibObject":"n1","nvpair":[{"name":"foo","value":"bar"}]}`))
	request.Header.Set("Content-Type", "application/json")
	response := httptest.NewRecorder()
	serveNodeFields(response, request, "utilizations", true, func() ([]Node, error) { return nodes, nil }, func(node string, change crmsh.AttributeChange) error {
		require.Equal(t, "n1", node)
		calls = append(calls, change)
		return nil
	}, nil)
	require.Equal(t, 200, response.Code, response.Body.String())
	require.Len(t, calls, 2)
	require.Equal(t, crmsh.AttributeDelete, calls[0].Action)
	require.Equal(t, "obsolete", calls[0].Name)
	require.Equal(t, crmsh.AttributeSet, calls[1].Action)
	require.Equal(t, "foo", calls[1].Name)
	require.Equal(t, "bar", *calls[1].Value)
	require.Equal(t, "false", nodes[0].Attributes[0].Value)
}

func TestBatchNodeFields(t *testing.T) {
	fixture := strings.Replace(batchCIBFixture, `<node id="1" uname="n1"/>`, `<node id="1" uname="n1"><instance_attributes id="attrs"><nvpair name="site" value="old"/></instance_attributes><utilization id="util"><nvpair name="foo" value="bar"/></utilization></node>`, 1)
	for _, section := range []string{"attributes", "utilizations"} {
		for _, operation := range []string{"fetch", "submit"} {
			t.Run(section+"/"+operation, func(t *testing.T) {
				backend, calls := batchTestBackend(t)
				backend.run = func(_ context.Context, live bool, name string, args []string, input string) ([]byte, error) {
					*calls = append(*calls, batchTestCall{live: live, name: name, args: args, input: input})
					require.False(t, live, "Node editing must never execute commands against the live CIB")
					if name == "cibadmin" && reflect.DeepEqual(args, []string{"-Ql"}) {
						return []byte(fixture), nil
					}
					if name == "cibadmin" && len(args) > 0 && args[0] == "--delete" {
						return nil, nil
					}
					if name == "crm" {
						return nil, nil
					}
					return nil, fmt.Errorf("Unexpected command %s %v", name, args)
				}
				body := `{"CibObject":"n1","nvpair":[{"name":"foo","value":"updated"}]}`
				response := batchTestRequest(backend, "POST", "node/"+section+"/"+operation, body)
				require.Equal(t, 200, response.Code, response.Body.String())
				if operation == "fetch" {
					if section == "attributes" {
						require.Contains(t, response.Body.String(), `"name":"site"`)
					} else {
						require.Contains(t, response.Body.String(), `"value":"bar"`)
					}
					require.Len(t, *calls, 1)
				} else {
					action := "attribute"
					if section == "utilizations" {
						action = "utilization"
					}
					require.Equal(t, []string{"node", action, "n1", "set", "foo", "updated"}, (*calls)[len(*calls)-1].args)
					if section == "attributes" {
						require.Equal(t, []string{"node", "attribute", "n1", "delete", "site"}, (*calls)[1].args)
					}
				}
				*calls = nil
				response = batchTestRequest(backend, "POST", "node/"+section+"/submit", `{"CibObject":"n1","nvpair":[]}`)
				require.Equal(t, 200, response.Code, response.Body.String())
				if section == "utilizations" {
					require.Equal(t, "cibadmin", (*calls)[1].name)
					require.Equal(t, []string{"--delete", "--xpath", "/cib/configuration/nodes/node[@id='1']/utilization"}, (*calls)[1].args)
				} else {
					require.Equal(t, "delete", (*calls)[1].args[3])
				}
				require.Len(t, *calls, 2)
			})
		}
	}
}

func TestBatchNodeInvalidRequests(t *testing.T) {
	for _, body := range []string{`{`, `{"CibObject":"missing","nvpair":[]}`, `{"CibObject":"n1","nvpair":[{"name":"","value":"bar"}]}`, `{"CibObject":"n1","nvpair":[{"name":"foo","value":"bar"},{"name":"foo","value":"other"}]}`} {
		backend, calls := batchTestBackend(t)
		response := batchTestRequest(backend, "POST", "node/utilizations/submit", body)
		require.GreaterOrEqual(t, response.Code, 400)
		for _, call := range *calls {
			require.Equal(t, "cibadmin", call.name)
			require.False(t, call.live)
		}
	}
	backend, calls := batchTestBackend(t)
	response := batchTestRequest(backend, "GET", "node/utilizations/submit", "")
	require.Equal(t, 405, response.Code)
	require.Empty(t, *calls)
}

func TestLiveNodeUtilizationRemovesEmptyContainer(t *testing.T) {
	calls := filepath.Join(t.TempDir(), "calls")
	t.Setenv("NODE_TEST_CALLS", calls)
	installFakeCibadmin(t, `#!/bin/sh
printf '%s\n' "$*" >> "$NODE_TEST_CALLS"
if [ "$1" = "-Ql" ]; then
 cat <<'XML'
<cib><configuration><nodes><node id="1" uname="n1"><instance_attributes id="attrs"><nvpair id="site" name="site" value="keep"/></instance_attributes><utilization id="util"><nvpair id="foo" name="foo" value="bar"/></utilization></node><node id="2" uname="n2"><utilization id="other"><nvpair name="cpu" value="1"/></utilization></node></nodes></configuration></cib>
XML
fi
`)
	response := httptest.NewRecorder()
	request := httptest.NewRequest("POST", "/api/cib/node/utilizations/submit", strings.NewReader(`{"CibObject":"n1","nvpair":[]}`))
	request.Header.Set("Content-Type", "application/json")
	SubmitNodeUtilizations(response, request)
	require.Equal(t, 200, response.Code, response.Body.String())
	data, err := os.ReadFile(calls)
	require.NoError(t, err)
	require.Equal(t, "-Ql\n--delete --xpath /cib/configuration/nodes/node[@id='1']/utilization\n", string(data))
}
