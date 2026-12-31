package api

import (
	"encoding/json"
	"errors"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

// MCPDB2Handler runs the same crmsh wizard as the IBM DB2 Database page.
// This creates a database, service IP and filesystem in an initially stopped group.
func MCPDB2Handler(w http.ResponseWriter, r *http.Request) {
	serveMCPDB2(w, r, runDB2Command)
}

func serveMCPDB2(w http.ResponseWriter, r *http.Request, run db2Command) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input crmsh.DB2
	if !decodeMCPConfigure(w, r, "IBM DB2 Database", &input) {
		return
	}
	result, err := crmsh.ConfigureDB2(r.Context(), run, input)
	if err != nil {
		if errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
			http.Error(w, err.Error(), 400)
		} else {
			http.Error(w, "Unable to configure IBM DB2 Database", 500)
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
