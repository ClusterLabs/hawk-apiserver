package crmsh

import (
	"context"
	"fmt"
	"strings"
)

// NestedScriptParams preserves crmsh's named steps for composite configurations.
type NestedScriptParams map[string]any

type NestedScriptCommand func(context.Context, string, NestedScriptParams) ([]byte, error)

// DB2 configures a database together with its service IP and filesystem.
type DB2 struct {
	ID           string `json:"id"`
	IP           string `json:"ip"`
	Device       string `json:"device"`
	Instance     string `json:"instance,omitempty"`
	VirtualIPID  string `json:"virtual_ip_id,omitempty"`
	FilesystemID string `json:"filesystem_id,omitempty"`
	CIDRNetmask  string `json:"cidr_netmask,omitempty"`
	NIC          string `json:"nic,omitempty"`
	Directory    string `json:"directory,omitempty"`
	FSType       string `json:"fstype,omitempty"`
	Options      string `json:"options,omitempty"`
}

// ConfigureDB2 uses the installed DB2 script, retaining its defaults for omitted
// fields. crmsh verifies the complete configuration before anything is applied.
func ConfigureDB2(ctx context.Context, run NestedScriptCommand, input DB2) (ScriptResult, error) {
	for _, field := range []struct{ name, value string }{{"id", input.ID}, {"ip", input.IP}, {"device", input.Device}} {
		if strings.TrimSpace(field.value) == "" {
			return ScriptResult{}, invalidDefinition(fmt.Errorf("%s is required", field.name))
		}
	}
	for _, id := range []string{input.ID, input.VirtualIPID, input.FilesystemID} {
		if strings.ContainsAny(id, " \t\r\n") {
			return ScriptResult{}, invalidDefinition(fmt.Errorf("Must be a valid resource ID"))
		}
	}
	ip := map[string]any{"ip": input.IP}
	filesystem := map[string]any{"device": input.Device}
	params := NestedScriptParams{"id": input.ID, "virtual-ip": ip, "filesystem": filesystem}
	if input.Instance != "" {
		params["instance"] = input.Instance
	}
	for name, value := range map[string]string{"id": input.VirtualIPID, "cidr_netmask": input.CIDRNetmask, "nic": input.NIC} {
		if value != "" {
			ip[name] = value
		}
	}
	for name, value := range map[string]string{"id": input.FilesystemID, "directory": input.Directory, "fstype": input.FSType, "options": input.Options} {
		if value != "" {
			filesystem[name] = value
		}
	}
	return ApplyNestedScript(ctx, params, run, "DB2"), nil
}

// ApplyNestedScript shares verification and action-result checks with flat scripts.
func ApplyNestedScript(ctx context.Context, params NestedScriptParams, run NestedScriptCommand, title string) ScriptResult {
	return ApplyScript(ctx, nil, func(ctx context.Context, operation string, _ ScriptParams) ([]byte, error) {
		return run(ctx, operation, params)
	}, title)
}
