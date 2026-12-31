package api

import (
	"encoding/json"
	"errors"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

// MCPVirtualIPHandler runs the same crmsh wizard as the Virtual IP page.
// This creates a live IPaddr2 resource, which Pacemaker may start immediately.
func MCPVirtualIPHandler(w http.ResponseWriter, r *http.Request) {
	serveMCPVirtualIP(w, r, runVirtualIPCommand)
}

func serveMCPVirtualIP(w http.ResponseWriter, r *http.Request, run resourceWizardCommand) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input crmsh.VirtualIP
	if !decodeMCPConfigure(w, r, "Virtual IP", &input) {
		return
	}
	result, err := crmsh.ConfigureVirtualIP(r.Context(), run, input)
	if err != nil {
		if errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
			http.Error(w, err.Error(), 400)
		} else {
			http.Error(w, "Unable to configure Virtual IP", 500)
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
