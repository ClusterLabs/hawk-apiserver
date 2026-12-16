package api

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

func BatchNodeEditHandler(w http.ResponseWriter, r *http.Request) {
	batch.mu.Lock()
	defer batch.mu.Unlock()
	serveNodeEdit(w, r, func() ([]Node, error) {
		cib, _, err := batch.readCIB(r.Context(), false)
		return cib.Configuration.Nodes, err
	})
}

// Both editors replace only the requested section, preserving all other node fields.
func serveNodeFields(w http.ResponseWriter, r *http.Request, section string, submit bool,
	read func() ([]Node, error), change func(string, crmsh.AttributeChange) error, removeUtilization func(string) error) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var input struct {
		NodeName string   `json:"CibObject"`
		Pairs    []Nvpair `json:"nvpair"`
	}
	if !readBatchJSON(w, r, &input) {
		return
	}
	nodes, err := read()
	if err != nil {
		batchError(w, 500, err)
		return
	}
	var node *Node
	for i := range nodes {
		if nodes[i].Uname == input.NodeName {
			node = &nodes[i]
			break
		}
	}
	if node == nil {
		batchError(w, 404, fmt.Errorf("Node %s not found", input.NodeName))
		return
	}
	pairs := node.Attributes
	if section == "utilizations" {
		pairs = node.Utilizations
	}
	if !submit {
		batchJSON(w, pairs)
		return
	}
	names := make(map[string]bool)
	for _, pair := range input.Pairs {
		if strings.TrimSpace(pair.Name) == "" || strings.TrimSpace(pair.Value) == "" ||
			strings.ContainsAny(pair.Name, "\r\n\x00'") || strings.ContainsAny(pair.Value, "\r\n\x00'") || names[pair.Name] {
			batchError(w, 400, fmt.Errorf("Invalid or duplicate node attribute"))
			return
		}
		names[pair.Name] = true
	}
	if section == "utilizations" && len(input.Pairs) == 0 && len(pairs) > 0 {
		if err := removeUtilization(node.ID); err != nil {
			batchError(w, 500, err)
			return
		}
		pairs = nil
	}
	for _, pair := range pairs {
		if !names[pair.Name] {
			if err := change(node.Uname, crmsh.AttributeChange{Action: crmsh.AttributeDelete, Name: pair.Name}); err != nil {
				batchError(w, 500, err)
				return
			}
		}
	}
	for _, pair := range input.Pairs {
		if err := change(node.Uname, crmsh.AttributeChange{Action: crmsh.AttributeSet, Name: pair.Name, Value: &pair.Value}); err != nil {
			batchError(w, 500, err)
			return
		}
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode("")
}

func (b *batchBackend) nodeFields(w http.ResponseWriter, r *http.Request, ctx context.Context, operation string) {
	section := strings.Split(operation, "/")[1]
	serveNodeFields(w, r, section, strings.HasSuffix(operation, "/submit"), func() ([]Node, error) {
		cib, _, err := b.readCIB(ctx, false)
		return cib.Configuration.Nodes, err
	}, func(node string, change crmsh.AttributeChange) error {
		command := "attribute"
		if section == "utilizations" {
			command = "utilization"
		}
		args := []string{"node", command, node, string(change.Action), change.Name}
		if change.Value != nil {
			args = append(args, *change.Value)
		}
		_, err := b.crmshRunner(false).Execute(ctx, args, "")
		return err
	}, func(id string) error {
		return removeNodeUtilization(ctx, b.cibAdmin(false), id)
	})
}

func removeNodeUtilization(ctx context.Context, run cibadmin.Runner, id string) error {
	if id == "" || strings.ContainsAny(id, "'\r\n\x00") {
		return fmt.Errorf("Invalid node ID")
	}
	_, err := run.DeleteXPath(ctx, "/cib/configuration/nodes/node[@id='"+id+"']/utilization")
	return err
}
