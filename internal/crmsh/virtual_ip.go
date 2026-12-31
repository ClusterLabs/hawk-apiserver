package crmsh

import (
	"context"
	"fmt"
)

// VirtualIP describes a service IP resource, independently of any web form.
type VirtualIP struct {
	ID          string `json:"id"`
	IP          string `json:"ip"`
	CIDRNetmask string `json:"cidr_netmask,omitempty"`
	Broadcast   string `json:"broadcast,omitempty"`
	NIC         string `json:"nic,omitempty"`
}

// ConfigureVirtualIP uses crmsh's virtual-ip script. The injected runner selects
// live or shadow execution and records commands without coupling this operation
// to HTTP. Verification must complete before applying the configuration.
func ConfigureVirtualIP(ctx context.Context, run ScriptCommand, input VirtualIP) (ScriptResult, error) {
	params := ScriptParams{"id": input.ID, "ip": input.IP}
	for name, value := range map[string]string{"cidr_netmask": input.CIDRNetmask, "broadcast": input.Broadcast, "nic": input.NIC} {
		if value != "" {
			params[name] = value
		}
	}
	return ConfigureVirtualIPParams(ctx, run, params)
}

// ConfigureVirtualIPParams also accepts advanced parameters from the web editor.
// crmsh's installed definition determines which parameters are supported.
func ConfigureVirtualIPParams(ctx context.Context, run ScriptCommand, params ScriptParams) (ScriptResult, error) {
	definition, err := LoadScriptDefinition(ctx, run, "Virtual IP")
	if err != nil {
		return ScriptResult{}, fmt.Errorf("load Virtual IP definition: %w", err)
	}
	if err := ValidateScriptParams(params, definition, "Virtual IP"); err != nil {
		return ScriptResult{}, invalidDefinition(err)
	}
	return ApplyScript(ctx, params, run, "Virtual IP"), nil
}
