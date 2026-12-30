package api

import (
	"encoding/json"
	"net/http"
)

// MCPVirtualIPWizardHandler runs the same crmsh wizard as the Virtual IP page.
// This creates a live IPaddr2 resource, which Pacemaker may start immediately.
func MCPVirtualIPWizardHandler(w http.ResponseWriter, r *http.Request) {
	serveMCPVirtualIPWizard(w, r, runVirtualIPCommand)
}

func serveMCPVirtualIPWizard(w http.ResponseWriter, r *http.Request, run resourceWizardCommand) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input struct {
		ID          string `json:"id"`
		IP          string `json:"ip"`
		CIDRNetmask string `json:"cidr_netmask,omitempty"`
		Broadcast   string `json:"broadcast,omitempty"`
		NIC         string `json:"nic,omitempty"`
	}
	if !decodeMCPConfigure(w, r, "Virtual IP wizard", &input) {
		return
	}
	params := wizardParams{"id": input.ID, "ip": input.IP}
	for name, value := range map[string]string{"cidr_netmask": input.CIDRNetmask, "broadcast": input.Broadcast, "nic": input.NIC} {
		if value != "" {
			params[name] = value
		}
	}
	definition, err := loadVirtualIPDefinition(r.Context(), run)
	if err != nil {
		http.Error(w, "Unable to load Virtual IP wizard", http.StatusInternalServerError)
		return
	}
	if err := validateVirtualIPParams(params, definition); err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	result := applyResourceWizard(r.Context(), params, run, virtualIPConfig)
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
