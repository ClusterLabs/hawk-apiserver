package crmsh

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"regexp"
	"strings"
)

type ScriptParams map[string]string

type ScriptParameter struct {
	Advanced  bool   `json:"advanced"`
	Label     string `json:"-"`
	Name      string `json:"name"`
	Shortdesc string `json:"shortdesc"`
	Longdesc  string `json:"longdesc"`
	Type      string `json:"type"`
	Required  bool   `json:"required"`
	Example   string `json:"example"`
	Value     string `json:"value"`
}

// crmsh returns actual booleans for values such as database.install.
// Keep the form-facing representation textual, as Rails' select_tag does.
func (p *ScriptParameter) UnmarshalJSON(data []byte) error {
	type plain ScriptParameter
	var value struct {
		*plain
		Value json.RawMessage `json:"value"`
	}
	value.plain = (*plain)(p)
	if err := json.Unmarshal(data, &value); err != nil {
		return err
	}
	if len(value.Value) == 0 || string(value.Value) == "null" {
		p.Value = ""
		return nil
	}
	var text string
	if json.Unmarshal(value.Value, &text) == nil {
		p.Value = text
		return nil
	}
	var boolean bool
	if json.Unmarshal(value.Value, &boolean) == nil {
		p.Value = fmt.Sprint(boolean)
		return nil
	}
	var number json.Number
	if json.Unmarshal(value.Value, &number) == nil {
		p.Value = number.String()
		return nil
	}
	return fmt.Errorf("Unsupported wizard parameter value")
}

type ScriptStep struct {
	Name       string            `json:"name"`
	Shortdesc  string            `json:"shortdesc"`
	Longdesc   string            `json:"longdesc"`
	Required   bool              `json:"required"`
	Parameters []ScriptParameter `json:"parameters"`
	Steps      []ScriptStep      `json:"steps"`
}
type ScriptDefinition struct {
	Shortdesc string       `json:"shortdesc"`
	Longdesc  string       `json:"longdesc"`
	Steps     []ScriptStep `json:"steps"`
}

type ScriptAction struct {
	Number    int             `json:"-"`
	RC        json.RawMessage `json:"rc,omitempty"`
	Name      string          `json:"name"`
	Shortdesc string          `json:"shortdesc"`
	Longdesc  string          `json:"longdesc"`
	Text      string          `json:"text"`
	Output    string          `json:"output,omitempty"`
	Error     string          `json:"error,omitempty"`
}
type ScriptResult struct {
	Actions []ScriptAction `json:"actions"`
	Output  string         `json:"output"`
	Errors  []string       `json:"errors"`
}

type ScriptCommand func(context.Context, string, ScriptParams) ([]byte, error)

func LoadScriptDefinition(ctx context.Context, run ScriptCommand, title string) (ScriptDefinition, error) {
	out, err := run(ctx, "show", nil)
	if err != nil {
		return ScriptDefinition{}, err
	}
	var definition ScriptDefinition
	if err := json.Unmarshal(bytes.TrimSpace(out), &definition); err != nil {
		return definition, err
	}
	if len(definition.Steps) != 1 {
		return definition, fmt.Errorf("Unsupported %s wizard definition", title)
	}
	for i := range definition.Steps[0].Parameters {
		p := &definition.Steps[0].Parameters[i]
		if p.Type == "boolean" {
			switch strings.ToLower(p.Example) {
			case "yes", "1":
				p.Example = "true"
			case "no", "0":
				p.Example = "false"
			}
		}
		p.Label = strings.NewReplacer("_", " ", "-", " ").Replace(p.Name)
		// WizardHelper.sanitize_value suppresses unresolved template expressions.
		if strings.Contains(p.Value, "{{") {
			p.Value = ""
		}
	}
	return definition, nil
}

var wizardDigits = regexp.MustCompile(`^[0-9]+$`)

func ValidateScriptParams(params ScriptParams, definition ScriptDefinition, title string) error {
	allowed := map[string]ScriptParameter{}
	for _, p := range definition.Steps[0].Parameters {
		allowed[p.Name] = p
	}
	for name := range params {
		if _, ok := allowed[name]; !ok {
			return fmt.Errorf("Invalid %s wizard parameter: %s", title, name)
		}
	}
	for _, p := range definition.Steps[0].Parameters {
		value := params[p.Name]
		if p.Required && strings.TrimSpace(value) == "" {
			return fmt.Errorf("%s is required", p.Label)
		}
		if p.Type == "resource" && strings.Contains(value, " ") {
			return fmt.Errorf("Must be a valid resource ID")
		}
		if !p.Advanced && (p.Type == "integer" || p.Type == "port") && value != "" && !wizardDigits.MatchString(value) {
			return fmt.Errorf("%s must contain only digits", p.Label)
		}
	}
	// crmsh remains responsible for IP address, RA, and cluster validation.
	return nil
}

func ScriptCommandResult(ctx context.Context, operation string, run func(context.Context, string) ([]byte, error)) ScriptResult {
	out, err := run(ctx, operation)
	result := ScriptResult{Actions: []ScriptAction{}, Errors: []string{}}
	if err != nil {
		result.Errors = append(result.Errors, strings.TrimSpace(stripScriptANSI(err.Error())))
	}
	scanner := bufio.NewScanner(bytes.NewReader(out))
	scanner.Buffer(make([]byte, 4096), 8<<20)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "Password:") {
			continue
		}
		var action ScriptAction
		if err := json.Unmarshal([]byte(line), &action); err != nil {
			result.Errors = append(result.Errors, line)
			continue
		}
		if operation == "run" && len(action.RC) > 0 {
			// crmsh's JsonPrinter emits boolean success, while some versions use
			// process exit codes. Do not mistake a failed action for report output.
			var success bool
			var code int
			failed := false
			if json.Unmarshal(action.RC, &success) == nil {
				failed = !success
			} else if json.Unmarshal(action.RC, &code) == nil {
				failed = code != 0
			} else {
				result.Errors = append(result.Errors, "Invalid health action result")
				continue
			}
			if failed && action.Error == "" {
				action.Error = action.Shortdesc + ": wizard action failed"
				if action.Output != "" {
					action.Error += "\n" + action.Output
				}
			}
		}
		if action.Error != "" {
			result.Errors = append(result.Errors, action.Error)
			continue
		}
		action.Text = strings.ReplaceAll(action.Text, "\t", "    ")
		action.Number = len(result.Actions) + 1
		result.Actions = append(result.Actions, action)
		// Ruby presents the last output in the report dialog.
		if operation == "run" {
			result.Output = action.Output
		}
	}
	if err := scanner.Err(); err != nil {
		result.Errors = append(result.Errors, err.Error())
	}
	if operation == "run" && len(result.Actions) == 0 && len(result.Errors) == 0 {
		result.Errors = append(result.Errors, "Wizard returned no execution results")
	}
	return result
}

func ApplyScript(ctx context.Context, params ScriptParams, run ScriptCommand, title string) ScriptResult {
	result := scriptResult(ctx, "verify", params, run)
	if len(result.Errors) == 0 {
		expected := len(result.Actions)
		result = scriptResult(ctx, "run", params, run)
		if len(result.Errors) == 0 && len(result.Actions) != expected {
			result.Errors = append(result.Errors, fmt.Sprintf("%s wizard returned %d of %d expected action results", title, len(result.Actions), expected))
		}
	}
	return result
}

func scriptResult(ctx context.Context, operation string, params ScriptParams, run ScriptCommand) ScriptResult {
	return ScriptCommandResult(ctx, operation, func(ctx context.Context, op string) ([]byte, error) { return run(ctx, op, params) })
}

var scriptANSI = regexp.MustCompile("\x1b\\[[0-?]*[ -/]*[@-~]")

func stripScriptANSI(value string) string { return scriptANSI.ReplaceAllString(value, "") }
