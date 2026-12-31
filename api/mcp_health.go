package api

import (
	"encoding/json"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

func MCPVerifyHealthHandler(w http.ResponseWriter, r *http.Request) {
	serveMCPVerifyHealth(w, r, runHealthCommand)
}

func serveMCPVerifyHealth(w http.ResponseWriter, r *http.Request, run healthCommand) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input struct{}
	if !decodeMCPConfigure(w, r, "health check", &input) {
		return
	}
	result := crmsh.VerifyHealthAndConfiguration(r.Context(), run)
	w.Header().Set("Content-Type", "application/json")
	status := "ok"
	if len(result.Errors) > 0 {
		status = "error"
		w.WriteHeader(http.StatusUnprocessableEntity)
	}
	_ = json.NewEncoder(w).Encode(struct {
		Status string `json:"status"`
		healthResult
	}{Status: status, healthResult: result})
}
