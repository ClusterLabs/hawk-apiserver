package api

import (
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestPrimitiveUpdateChecksExistenceBeforeMutation(t *testing.T) {
	for _, tc := range []struct {
		name, id, xml string
		status        int
	}{
		{"missing", "missing", `<cib><configuration><resources><primitive id="other"/></resources></configuration></cib>`, 404},
		{"wrong type", "group1", `<cib><configuration><resources><group id="group1"><primitive id="p1"/></group></resources></configuration></cib>`, 404},
		{"nested primitive", "p1", `<cib><configuration><resources><clone id="c1"><group id="g1"><primitive id="p1"/></group></clone></resources></configuration></cib>`, 200},
		{"invalid id", "bad'id", `<cib><configuration/></cib>`, 400},
		{"invalid CIB", "p1", `<cib/>`, 500},
	} {
		t.Run(tc.name, func(t *testing.T) {
			calls := filepath.Join(t.TempDir(), "calls")
			t.Setenv("PRIMITIVE_TEST_CALLS", calls)
			t.Setenv("PRIMITIVE_TEST_CIB", tc.xml)
			installFakeCibadmin(t, `#!/bin/sh
printf '%s\n' "$*" >> "$PRIMITIVE_TEST_CALLS"
if [ "$*" != "-Ql" ]; then exit 1; fi
printf '%s' "$PRIMITIVE_TEST_CIB"
`)
			response := httptest.NewRecorder()
			payload := `{"id":"` + tc.id + `"}`
			if tc.status == 404 {
				payload = `{"id":"` + tc.id + `","meta_attributes":{"nvpair":[{"name":"target-role","value":"Stopped"}]}}`
			}
			PrimitiveUpdateHandler(response, httptest.NewRequest("POST", "/api/cib/primitive/update", strings.NewReader(payload)))
			require.Equal(t, tc.status, response.Code, response.Body.String())
			data, err := os.ReadFile(calls)
			if tc.status == 400 {
				require.True(t, os.IsNotExist(err))
				return
			}
			require.NoError(t, err)
			require.Equal(t, "-Ql\n", string(data), "An absent or unchanged primitive must not trigger writes")
		})
	}
}

func TestPrimitiveUpdateCIBQueryFailure(t *testing.T) {
	installFakeCibadmin(t, "#!/bin/sh\nexit 1\n")
	response := httptest.NewRecorder()
	PrimitiveUpdateHandler(response, httptest.NewRequest("POST", "/api/cib/primitive/update", strings.NewReader(`{"id":"p1"}`)))
	require.Equal(t, 500, response.Code)
}
