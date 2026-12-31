package crmsh

import (
	"context"
	"fmt"
)

// Oracle describes the database and listener configured together by crmsh.
type Oracle struct {
	ID       string `json:"id"`
	SID      string `json:"sid,omitempty"`
	Listener string `json:"listener,omitempty"`
	Home     string `json:"home,omitempty"`
	User     string `json:"user,omitempty"`
}

// ConfigureOracle validates and applies the same script as the Oracle web page.
// Omitted settings use defaults from the installed crmsh script definition.
func ConfigureOracle(ctx context.Context, run ScriptCommand, input Oracle) (ScriptResult, error) {
	definition, err := LoadScriptDefinition(ctx, run, "Oracle Database")
	if err != nil {
		return ScriptResult{}, fmt.Errorf("load Oracle Database definition: %w", err)
	}
	params := ScriptParams{"id": input.ID}
	values := map[string]string{"sid": input.SID, "listener": input.Listener, "home": input.Home, "user": input.User}
	for _, parameter := range definition.Steps[0].Parameters {
		if value, ok := values[parameter.Name]; ok {
			if value == "" {
				value = parameter.Value
			}
			params[parameter.Name] = value
		}
	}
	if err := ValidateScriptParams(params, definition, "Oracle Database"); err != nil {
		return ScriptResult{}, invalidDefinition(err)
	}
	return ApplyScript(ctx, params, run, "Oracle Database"), nil
}
