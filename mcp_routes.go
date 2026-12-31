package main

import (
	"bytes"
	"encoding/json"
	"io"
	"log"
	"net/http"
	"strings"
	"unicode"

	"github.com/ClusterLabs/hawk-apiserver/api"
	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

func registerMCPRoutes(mux *http.ServeMux) {
	mux.HandleFunc("/api/mcp/v1/configure/oracle", methodOnly(http.MethodPost, authMiddleware(api.MCPOracleHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/db2", methodOnly(http.MethodPost, authMiddleware(api.MCPDB2Handler)))
	mux.HandleFunc("/api/mcp/v1/configure/mysql", methodOnly(http.MethodPost, authMiddleware(api.MCPMySQLHandler)))
	mux.HandleFunc("/api/mcp/v1/operations/verify-health-and-configuration", methodOnly(http.MethodPost, authMiddleware(api.MCPVerifyHealthHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/email", methodOnly(http.MethodPost, authMiddleware(api.MCPEmailHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/virtual-ip", methodOnly(http.MethodPost, authMiddleware(api.MCPVirtualIPHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/start", methodOnly(http.MethodPost, authMiddleware(api.ResourceStartHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/stop", methodOnly(http.MethodPost, authMiddleware(api.ResourceStopHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/maintenance-on", methodOnly(http.MethodPost, authMiddleware(api.ResourceMaintenanceOnHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/maintenance-off", methodOnly(http.MethodPost, authMiddleware(api.ResourceMaintenanceOffHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/promote", methodOnly(http.MethodPost, authMiddleware(api.ClonePromoteHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/demote", methodOnly(http.MethodPost, authMiddleware(api.CloneDemoteHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/migrate", methodOnly(http.MethodPost, authMiddleware(api.ResourceMigrateHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/cleanup", methodOnly(http.MethodPost, authMiddleware(api.ResourceCleanupHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/clear", methodOnly(http.MethodPost, authMiddleware(api.ResourceClearHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/status", methodOnly(http.MethodGet, authMiddleware(api.MCPResourceStatusHandler)))
	mux.HandleFunc("/api/mcp/v1/resources/constraints", methodOnly(http.MethodGet, authMiddleware(mcpResourceConstraints)))
	mux.HandleFunc("/api/mcp/v1/nodes/status", methodOnly(http.MethodGet, authMiddleware(api.MCPNodeStatusHandler)))
	mux.HandleFunc("/api/mcp/v1/nodes/standby-on", methodOnly(http.MethodPost, authMiddleware(namedNodeOnly(api.NodeStandbyOnHandler))))
	mux.HandleFunc("/api/mcp/v1/nodes/standby-off", methodOnly(http.MethodPost, authMiddleware(namedNodeOnly(api.NodeStandbyOffHandler))))
	mux.HandleFunc("/api/mcp/v1/nodes/maintenance-on", methodOnly(http.MethodPost, authMiddleware(namedNodeOnly(api.NodeMaintenanceOnHandler))))
	mux.HandleFunc("/api/mcp/v1/nodes/maintenance-off", methodOnly(http.MethodPost, authMiddleware(namedNodeOnly(api.NodeMaintenanceOffHandler))))
	mux.HandleFunc("/api/mcp/v1/configure/location", methodOnly(http.MethodPost, authMiddleware(api.MCPLocationHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/location/get", methodOnly(http.MethodGet, authMiddleware(api.MCPGetLocationHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/location/update", methodOnly(http.MethodPost, authMiddleware(api.MCPUpdateLocationHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/colocation", methodOnly(http.MethodPost, authMiddleware(api.MCPColocationHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/order", methodOnly(http.MethodPost, authMiddleware(api.MCPOrderHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/primitive", methodOnly(http.MethodPost, authMiddleware(api.MCPPrimitiveHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/primitive/get", methodOnly(http.MethodGet, authMiddleware(api.MCPGetPrimitiveHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/primitive/update", methodOnly(http.MethodPost, authMiddleware(api.MCPUpdatePrimitiveHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/clone", methodOnly(http.MethodPost, authMiddleware(api.MCPCloneHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/group", methodOnly(http.MethodPost, authMiddleware(api.MCPGroupHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/tag", methodOnly(http.MethodPost, authMiddleware(api.MCPTagHandler)))
	mux.HandleFunc("/api/mcp/v1/configure/alert", methodOnly(http.MethodPost, authMiddleware(api.MCPAlertHandler)))
	for _, kind := range []string{"location", "colocation", "order", "primitive", "clone", "group", "tag", "alert"} {
		mux.HandleFunc("/api/mcp/v1/configure/"+kind+"/delete", methodOnly(http.MethodPost, authMiddleware(api.MCPDeleteHandler(kind))))
	}
}

func mcpResourceConstraints(w http.ResponseWriter, r *http.Request) {
	resourceID := r.URL.Query().Get("resource_id")
	if strings.TrimSpace(resourceID) == "" {
		http.Error(w, "Resource ID is required", http.StatusBadRequest)
		return
	}

	constraints, err := crmsh.ResourceConstraints(r.Context(), resourceID)
	if err != nil {
		log.Printf("MCP resource constraints: %v", err)
		http.Error(w, "Failed to read resource constraints", http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]string{
		"resource_id": resourceID,
		"constraints": constraints,
	})
}

func methodOnly(method string, next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != method {
			w.Header().Set("Allow", method)
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		next(w, r)
	}
}

func namedNodeOnly(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 4096))
		var node string
		if err != nil || json.Unmarshal(body, &node) != nil || node == "" ||
			strings.HasPrefix(node, "-") || strings.ContainsRune(node, '\'') ||
			strings.ContainsRune(node, 0) || strings.IndexFunc(node, unicode.IsSpace) >= 0 {
			http.Error(w, "A node name is required", http.StatusBadRequest)
			return
		}
		// crmsh parses a lone on, off, or lifetime keyword as a standby option.
		// Maintenance also treats on and off as options.
		switch node {
		case "on", "off", "reboot", "forever":
			http.Error(w, "Node name conflicts with a crmsh option", http.StatusBadRequest)
			return
		}
		r.Body = io.NopCloser(bytes.NewReader(body))
		next(w, r)
	}
}
