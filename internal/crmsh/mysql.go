package crmsh

import (
	"context"
	"fmt"
	"strconv"
)

// MySQL describes the basic MySQL/MariaDB resource configuration.
type MySQL struct {
	ID        string `json:"id"`
	TestTable string `json:"test_table,omitempty"`
	Install   bool   `json:"install,omitempty"`
}

// ConfigureMySQL verifies and applies the same crmsh script as the web wizard.
func ConfigureMySQL(ctx context.Context, run ScriptCommand, input MySQL) (ScriptResult, error) {
	params := ScriptParams{"id": input.ID, "install": strconv.FormatBool(input.Install)}
	if input.TestTable != "" {
		params["test_table"] = input.TestTable
	}
	return ConfigureMySQLParams(ctx, run, params)
}

// ConfigureMySQLParams preserves support for advanced web parameters.
func ConfigureMySQLParams(ctx context.Context, run ScriptCommand, params ScriptParams) (ScriptResult, error) {
	definition, err := LoadScriptDefinition(ctx, run, "Database")
	if err != nil {
		return ScriptResult{}, fmt.Errorf("load Database definition: %w", err)
	}
	if err := ValidateScriptParams(params, definition, "Database"); err != nil {
		return ScriptResult{}, invalidDefinition(err)
	}
	return ApplyScript(ctx, params, run, "Database"), nil
}
