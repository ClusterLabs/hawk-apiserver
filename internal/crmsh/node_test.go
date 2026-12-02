package crmsh

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestNodeMaintenanceCommand(t *testing.T) {
	for _, enabled := range []bool{true, false} {
		ctx, cancel := context.WithCancel(context.Background())
		cancel()
		var args []string
		ctx = WithCommandLogger(ctx, func(argv []string) { args = argv })
		err := NodeMaintenance(ctx, enabled, "node1")
		if !errors.Is(err, context.Canceled) {
			t.Fatalf("expected cancellation before execution, got %v", err)
		}
		value := "false"
		if enabled {
			value = "true"
		}
		expected := "-D plain -o core.add_quotes=no node attribute 'node1' 'set' 'maintenance' '" + value + "'"
		if strings.Join(args, " ") != expected {
			t.Fatalf("command = %v, want %s", args, expected)
		}
	}
}

func TestNodeMaintenanceValidation(t *testing.T) {
	for _, nodes := range [][]string{nil, {""}, {"node1", "bad\nnode"}} {
		called := false
		ctx := WithCommandLogger(context.Background(), func([]string) { called = true })
		if err := NodeMaintenance(ctx, true, nodes...); err == nil {
			t.Fatalf("accepted invalid nodes: %q", nodes)
		}
		if called {
			t.Fatal("started a command before validating all node names")
		}
	}
}

// This opt-in integration test writes only to a disposable CIB file. It never
// connects to a cluster, modifies a real shadow or executes resource agents.
func TestNodeMaintenanceOffline(t *testing.T) {
	if os.Getenv("HAWK_CRM_MAINTENANCE_TEST") != "1" {
		t.Skip("requires installed crmsh; set HAWK_CRM_MAINTENANCE_TEST=1")
	}
	path := filepath.Join(t.TempDir(), "cib.xml")
	xml := `<cib crm_feature_set="3.20.5" validate-with="pacemaker-4.0" admin_epoch="0" epoch="1" num_updates="0"><configuration><crm_config/><nodes><node id="1" uname="node1"/><node id="2" uname="node2"/></nodes><resources/><constraints/></configuration><status/></cib>`
	if err := os.WriteFile(path, []byte(xml), 0600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("CIB_file", path)
	t.Setenv("CIB_shadow", "")
	for _, enabled := range []bool{true, false} {
		if err := NodeMaintenance(context.Background(), enabled, "node1", "node2"); err != nil {
			t.Fatal(err)
		}
		data, err := os.ReadFile(path)
		if err != nil {
			t.Fatal(err)
		}
		value := "false"
		if enabled {
			value = "true"
		}
		if strings.Count(string(data), `name="maintenance" value="`+value+`"`) != 2 {
			t.Fatalf("unexpected CIB: %s", data)
		}
	}
}
