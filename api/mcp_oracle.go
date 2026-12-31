package api

import (
	"encoding/json"
	"errors"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

// MCPOracleHandler runs the same crmsh wizard as the Oracle Database page.
// This creates a database and listener resources, which Pacemaker may start immediately.
func MCPOracleHandler(w http.ResponseWriter, r *http.Request) {
	serveMCPOracle(w, r, runOracleCommand)
}

func serveMCPOracle(w http.ResponseWriter, r *http.Request, run resourceWizardCommand) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input crmsh.Oracle
	if !decodeMCPConfigure(w, r, "Oracle Database", &input) {
		return
	}
	result, err := crmsh.ConfigureOracle(r.Context(), run, input)
	if err != nil {
		if errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
			http.Error(w, err.Error(), 400)
		} else {
			http.Error(w, "Unable to configure Oracle Database", 500)
		}
		return
	}
	w.Header().Set("Content-Type", "application/json")
	if len(result.Errors) > 0 {
		w.WriteHeader(http.StatusUnprocessableEntity)
		_ = json.NewEncoder(w).Encode(result)
		return
	}
	_ = json.NewEncoder(w).Encode(struct {
		Status string `json:"status"`
		ID     string `json:"id"`
		healthResult
	}{Status: "ok", ID: input.ID, healthResult: result})
}
