package api

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os/exec"
	"strings"
	"time"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

type healthAction = crmsh.ScriptAction
type healthResult = crmsh.ScriptResult

type healthCommand func(context.Context, string) ([]byte, error)

func healthScriptCommand(ctx context.Context, operation string) (*exec.Cmd, error) {
	if operation != "show" && operation != "verify" && operation != "run" {
		return nil, fmt.Errorf("Invalid health wizard operation")
	}
	args := []any{operation, "health"}
	if operation != "show" {
		args = append(args, map[string]any{})
	}
	data, _ := json.Marshal(args)
	quoted := "script json \"" + strings.NewReplacer("\\", "\\\\", "\"", "\\\"").Replace(string(data)) + "\"\n"
	cmd := crmsh.Command(ctx, "/usr/sbin/crm", "-f", "/dev/stdin")
	cmd.Env = batchEnvironment(cmd.Environ(), !wizardIsBatch(ctx))
	cmd.Stdin = strings.NewReader(quoted)
	return cmd, nil
}

func runHealthCommand(ctx context.Context, operation string) (out []byte, err error) {
	started := time.Now()
	log.Printf("Health wizard %s started", operation)
	defer func() {
		log.Printf("Health wizard %s finished: duration=%s success=%t output_bytes=%d", operation, time.Since(started).Round(time.Millisecond), err == nil, len(out))
	}()
	cmd, err := healthScriptCommand(ctx, operation)
	if err != nil {
		return nil, err
	}
	recordWizardCommand(ctx, "health", operation, map[string]any{})
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	out, err = cmd.Output()
	if err != nil {
		return out, fmt.Errorf("%s: %w", strings.TrimSpace(stderr.String()), err)
	}
	// CrmScript.run treats stderr as a verification/execution error.
	if strings.TrimSpace(stderr.String()) != "" {
		return out, fmt.Errorf("%s", strings.TrimSpace(stderr.String()))
	}
	return out, nil
}

func healthCommandResult(ctx context.Context, operation string, run healthCommand) healthResult {
	return wizardCommandResult(ctx, operation, run)
}

// Both wizard interfaces use crmsh's newline-delimited JSON action results.
func wizardCommandResult(ctx context.Context, operation string, run healthCommand) healthResult {
	return crmsh.ScriptCommandResult(ctx, operation, run)
}

func HealthWizardHandler(w http.ResponseWriter, r *http.Request) {
	serveHealthWizard(w, r, runHealthCommand)
}
func serveHealthWizard(w http.ResponseWriter, r *http.Request, run healthCommand) {
	r = wizardRequest(r)
	if r.URL.Path == wizardCIBBase(r)+"/wizards/health/submit" || r.URL.Path == wizardCIBBase(r)+"/wizards/health/submit/" {
		submitHealthWizard(w, r, run)
		return
	}
	if r.URL.Path != wizardCIBBase(r)+"/wizards/health" && r.URL.Path != wizardCIBBase(r)+"/wizards/health/" {
		http.NotFound(w, r)
		return
	}
	if r.Method != http.MethodGet && r.Method != http.MethodHead && r.Method != http.MethodPost && r.Method != http.MethodPatch {
		w.Header().Set("Allow", "GET, HEAD, POST, PATCH")
		http.Error(w, "Method not allowed", 405)
		return
	}
	out, err := run(r.Context(), "show")
	if err != nil {
		http.Error(w, "Unable to load health wizard: "+err.Error(), 500)
		return
	}
	var definition struct {
		Shortdesc string            `json:"shortdesc"`
		Longdesc  string            `json:"longdesc"`
		Steps     []json.RawMessage `json:"steps"`
	}
	if err := json.Unmarshal(bytes.TrimSpace(out), &definition); err != nil || len(definition.Steps) > 0 {
		http.Error(w, "Unable to load health wizard definition", 500)
		return
	}
	data := map[string]any{"Title": definition.Shortdesc, "Description": strings.Split(strings.ReplaceAll(definition.Longdesc, "\r\n", "\n"), "\n\n")}
	if r.Method == http.MethodPost || r.Method == http.MethodPatch {
		result := healthCommandResult(r.Context(), "verify", run)
		data["VerifyMode"] = true
		data["Actions"] = result.Actions
		data["Errors"] = result.Errors
	}
	renderWizardTemplate(w, r, "wizard_health", data)
}

func submitHealthWizard(w http.ResponseWriter, r *http.Request, run healthCommand) {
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
	// Health has no fields: never accept arbitrary script parameters from clients.
	var params map[string]json.RawMessage
	if err := json.Unmarshal([]byte(r.FormValue("pa")), &params); err != nil || params == nil || len(params) != 0 {
		http.Error(w, "Invalid health wizard parameters", 400)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	result := healthCommandResult(r.Context(), "verify", run)
	if len(result.Errors) == 0 {
		expectedActions := len(result.Actions)
		result = healthCommandResult(r.Context(), "run", run)
		if len(result.Errors) == 0 && len(result.Actions) != expectedActions {
			result.Errors = append(result.Errors, fmt.Sprintf("Health check returned %d of %d expected action results", len(result.Actions), expectedActions))
		}
	}
	log.Printf("Health wizard Apply: completed_actions=%d errors=%d", len(result.Actions), len(result.Errors))
	if len(result.Errors) > 0 {
		w.WriteHeader(http.StatusUnprocessableEntity)
		_ = json.NewEncoder(w).Encode(result.Errors)
		return
	}
	_ = json.NewEncoder(w).Encode(result)
}
