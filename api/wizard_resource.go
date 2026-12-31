package api

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"strings"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

type resourceWizardCommand = crmsh.ScriptCommand

func resourceWizardResult(ctx context.Context, operation string, params wizardParams, run resourceWizardCommand) healthResult {
	return wizardCommandResult(ctx, operation, func(ctx context.Context, operation string) ([]byte, error) { return run(ctx, operation, params) })
}
func loadResourceWizardDefinition(ctx context.Context, run resourceWizardCommand, title string) (resourceWizardDefinition, error) {
	return crmsh.LoadScriptDefinition(ctx, run, title)
}
func validateResourceWizardParams(params wizardParams, definition resourceWizardDefinition, title string) error {
	return crmsh.ValidateScriptParams(params, definition, title)
}

type resourceWizardConfig struct{ Name, Title string }

func serveResourceWizard(w http.ResponseWriter, r *http.Request, run resourceWizardCommand, config resourceWizardConfig) {
	r = wizardRequest(r)
	base := wizardCIBBase(r) + "/wizards/" + config.Name
	if r.URL.Path == base+"/submit" || r.URL.Path == base+"/submit/" {
		submitResourceWizard(w, r, run, config)
		return
	}
	if r.URL.Path != base && r.URL.Path != base+"/" {
		http.NotFound(w, r)
		return
	}
	if r.Method != http.MethodGet && r.Method != http.MethodHead && r.Method != http.MethodPost && r.Method != http.MethodPatch {
		w.Header().Set("Allow", "GET, HEAD, POST, PATCH")
		http.Error(w, "Method not allowed", 405)
		return
	}
	definition, err := loadResourceWizardDefinition(r.Context(), run, config.Title)
	if err != nil {
		http.Error(w, "Unable to load "+config.Title+" wizard: "+err.Error(), 500)
		return
	}
	params := recalledWizardValues(r, config.Name)
	basic := []wizardParameter{}
	advanced := []wizardParameter{}
	for _, p := range definition.Steps[0].Parameters {
		if p.Advanced {
			advanced = append(advanced, p)
		} else {
			basic = append(basic, p)
		}
	}
	data := map[string]any{"Title": definition.Shortdesc, "Description": strings.Split(definition.Longdesc, "\n\n"), "StepDescription": definition.Steps[0].Longdesc, "Parameters": definition.Steps[0].Parameters, "Basic": basic, "Advanced": advanced, "Values": params, "WizardName": config.Name}
	if r.Method == http.MethodPost || r.Method == http.MethodPatch {
		r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
		if err := r.ParseForm(); err != nil {
			http.Error(w, "Invalid request", 400)
			return
		}
		params = wizardParams{}
		for _, p := range definition.Steps[0].Parameters {
			if value := r.FormValue(config.Name + "." + p.Name); value != "" {
				params[p.Name] = value
			}
		}
		rememberWizardValues(w, r, config.Name, params)
		result := healthResult{Actions: []healthAction{}, Errors: []string{}}
		if err := validateResourceWizardParams(params, definition, config.Title); err != nil {
			result.Errors = append(result.Errors, err.Error())
		} else {
			result = resourceWizardResult(r.Context(), "verify", params, run)
		}
		data["VerifyMode"] = true
		data["Actions"] = result.Actions
		data["Errors"] = result.Errors
		pa, _ := json.Marshal(params)
		data["ParamsJSON"] = string(pa)
	}
	renderWizardTemplate(w, r, "wizard_resource", data)
}
func submitResourceWizard(w http.ResponseWriter, r *http.Request, run resourceWizardCommand, config resourceWizardConfig) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", 405)
		return
	}
	r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
	if err := r.ParseForm(); err != nil {
		http.Error(w, "Invalid request", 400)
		return
	}
	var params wizardParams
	if err := json.Unmarshal([]byte(r.FormValue("pa")), &params); err != nil || params == nil {
		http.Error(w, "Invalid "+config.Title+" wizard parameters", 400)
		return
	}
	var result healthResult
	if config.Name == "virtual-ip" || config.Name == "database" {
		var err error
		if config.Name == "database" {
			result, err = crmsh.ConfigureMySQLParams(r.Context(), run, params)
		} else {
			result, err = crmsh.ConfigureVirtualIPParams(r.Context(), run, params)
		}
		if err != nil {
			if errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
				http.Error(w, err.Error(), 400)
			} else {
				http.Error(w, err.Error(), 500)
			}
			return
		}
	} else {
		definition, err := loadResourceWizardDefinition(r.Context(), run, config.Title)
		if err != nil {
			http.Error(w, "Unable to load "+config.Title+" wizard: "+err.Error(), 500)
			return
		}
		if err := validateResourceWizardParams(params, definition, config.Title); err != nil {
			http.Error(w, err.Error(), 400)
			return
		}
		result = applyResourceWizard(r.Context(), params, run, config)

	}
	w.Header().Set("Content-Type", "application/json")
	if len(result.Errors) > 0 {
		w.WriteHeader(422)
		_ = json.NewEncoder(w).Encode(result.Errors)
		return
	}
	_ = json.NewEncoder(w).Encode(result)
}

// applyResourceWizard is shared by the browser and MCP transports. Verification
// must succeed before applying; missing action results are treated as failures.
func applyResourceWizard(ctx context.Context, params wizardParams, run resourceWizardCommand, config resourceWizardConfig) healthResult {
	return crmsh.ApplyScript(ctx, params, run, config.Title)
}
