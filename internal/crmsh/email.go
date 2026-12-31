package crmsh

import (
	"context"
	"fmt"
	"strings"
)

// Email describes an email notification primitive and its clone.
type Email struct {
	ID      string `json:"id"`
	Email   string `json:"email"`
	Subject string `json:"subject"`
}

// ConfigureEmail shares the web workflow without depending on HTTP or forms.
func ConfigureEmail(ctx context.Context, run ScriptCommand, input Email) (ScriptResult, error) {
	params := ScriptParams{"id": input.ID, "email": input.Email, "subject": input.Subject}
	if err := ValidateEmailParams(params); err != nil {
		return ScriptResult{}, invalidDefinition(err)
	}
	return ApplyScript(ctx, params, run, "Mail"), nil
}

func ValidateEmailParams(params ScriptParams) error {
	for name := range params {
		if name != "id" && name != "email" && name != "subject" {
			return fmt.Errorf("Invalid mail wizard parameter")
		}
	}
	if strings.TrimSpace(params["id"]) == "" {
		return fmt.Errorf("id is required")
	}
	if strings.Contains(params["id"], " ") {
		return fmt.Errorf("Must be a valid resource ID")
	}
	if strings.TrimSpace(params["email"]) == "" {
		return fmt.Errorf("email is required")
	}
	return nil
}
