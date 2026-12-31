package api

import (
	"encoding/json"
	"errors"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

// MCPMySQLHandler runs the same crmsh wizard as the MySQL/MariaDB Database page.
// This creates a live mysql resource, which Pacemaker may start immediately.
func MCPMySQLHandler(w http.ResponseWriter, r *http.Request) {
	serveMCPMySQL(w, r, runDatabaseCommand)
}

func serveMCPMySQL(w http.ResponseWriter, r *http.Request, run resourceWizardCommand) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input crmsh.MySQL
	if !decodeMCPConfigure(w, r, "MySQL/MariaDB Database", &input) {
		return
	}
	result, err := crmsh.ConfigureMySQL(r.Context(), run, input)
	if err != nil {
		if errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
			http.Error(w, err.Error(), 400)
		} else {
			http.Error(w, "Unable to configure MySQL/MariaDB Database", 500)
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
