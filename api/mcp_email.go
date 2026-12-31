package api

import (
	"encoding/json"
	"errors"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

// MCPEmailHandler runs the same crmsh wizard as the email notification page.
// This creates a live MailTo primitive and its clone.
func MCPEmailHandler(w http.ResponseWriter, r *http.Request) {
	serveMCPEmail(w, r, resourceWizardCommand(runMailtoCommand))
}

func serveMCPEmail(w http.ResponseWriter, r *http.Request, run resourceWizardCommand) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input crmsh.Email
	if !decodeMCPConfigure(w, r, "email notification", &input) {
		return
	}
	result, err := crmsh.ConfigureEmail(r.Context(), run, input)
	if err != nil {
		if errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
			http.Error(w, err.Error(), 400)
		} else {
			http.Error(w, "Unable to configure email notification", 500)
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
		Status      string `json:"status"`
		ID          string `json:"id"`
		PrimitiveID string `json:"primitive_id"`
		CloneID     string `json:"clone_id"`
		healthResult
	}{Status: "ok", ID: input.ID, PrimitiveID: input.ID, CloneID: "c-" + input.ID, healthResult: result})
}
