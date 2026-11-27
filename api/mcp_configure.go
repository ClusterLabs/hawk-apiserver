package api

import (
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

func MCPLocationHandler(w http.ResponseWriter, r *http.Request) {
	var location crmsh.Location
	if decodeMCPConfigure(w, r, "location", &location) {
		err := crmsh.ConfigureLocation(crmOperationContext(r.Context()), location)
		writeMCPConfigure(w, "location", location.ID, err)
	}
}

func MCPGetLocationHandler(w http.ResponseWriter, r *http.Request) {
	location, err := crmsh.GetLocation(r.Context(), loggedCIBAdmin(false), r.URL.Query().Get("id"))
	writeMCPDetails(w, "location", location, err)
}

func writeMCPDetails(w http.ResponseWriter, kind string, details any, err error) {
	if err != nil {
		switch {
		case errors.Is(err, crmsh.ErrObjectNotFound):
			http.Error(w, err.Error(), http.StatusNotFound)
		case errors.Is(err, crmsh.ErrInvalidLocation), errors.Is(err, crmsh.ErrInvalidResourceDefinition):
			http.Error(w, err.Error(), http.StatusBadRequest)
		default:
			log.Printf("MCP get %s: %v", kind, err)
			http.Error(w, "Failed to read "+kind, http.StatusInternalServerError)
		}
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(details)
}

func MCPUpdateLocationHandler(w http.ResponseWriter, r *http.Request) {
	var location crmsh.Location
	if !decodeMCPConfigure(w, r, "location", &location) {
		return
	}
	err := crmsh.UpdateLocation(r.Context(), loggedCIBAdmin(false), location)
	if errors.Is(err, crmsh.ErrLocationNotUpdatable) {
		http.Error(w, err.Error(), http.StatusConflict)
		return
	}
	writeMCPConfigure(w, "location", location.ID, err)
}

func MCPColocationHandler(w http.ResponseWriter, r *http.Request) {
	var colocation crmsh.Colocation
	if decodeMCPConfigure(w, r, "colocation", &colocation) {
		err := crmsh.ConfigureColocation(crmOperationContext(r.Context()), colocation)
		writeMCPConfigure(w, "colocation", colocation.ID, err)
	}
}

func MCPOrderHandler(w http.ResponseWriter, r *http.Request) {
	var order crmsh.Order
	if decodeMCPConfigure(w, r, "order", &order) {
		err := crmsh.ConfigureOrder(crmOperationContext(r.Context()), order)
		writeMCPConfigure(w, "order", order.ID, err)
	}
}

func decodeMCPConfigure(w http.ResponseWriter, r *http.Request, kind string, constraint any) bool {
	decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(constraint); err != nil || decoder.Decode(new(any)) != io.EOF {
		http.Error(w, "Invalid "+kind+" request", http.StatusBadRequest)
		return false
	}
	return true
}

func writeMCPConfigure(w http.ResponseWriter, kind, id string, err error) {
	if err != nil {
		if errors.Is(err, crmsh.ErrInvalidLocation) || errors.Is(err, crmsh.ErrInvalidConstraint) ||
			errors.Is(err, crmsh.ErrInvalidResourceDefinition) {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		log.Printf("MCP configure %s: %v", kind, err)
		http.Error(w, "Failed to configure "+kind, http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok", "id": id})
}

func MCPPrimitiveHandler(w http.ResponseWriter, r *http.Request) {
	var definition crmsh.Primitive
	if decodeMCPConfigure(w, r, "primitive", &definition) {
		err := crmsh.ConfigurePrimitive(crmOperationContext(r.Context()), definition)
		writeMCPConfigure(w, "primitive", definition.ID, err)
	}
}

func MCPGetPrimitiveHandler(w http.ResponseWriter, r *http.Request) {
	definition, err := crmsh.GetPrimitive(r.Context(), loggedCIBAdmin(false), r.URL.Query().Get("id"))
	writeMCPDetails(w, "primitive", definition, err)
}

func MCPUpdatePrimitiveHandler(w http.ResponseWriter, r *http.Request) {
	var update crmsh.PrimitiveUpdate
	if !decodeMCPConfigure(w, r, "primitive", &update) {
		return
	}
	err := crmsh.UpdatePrimitive(r.Context(), loggedCIBAdmin(false), update)
	if errors.Is(err, crmsh.ErrObjectNotFound) {
		http.Error(w, err.Error(), http.StatusNotFound)
		return
	}
	writeMCPConfigure(w, "primitive", update.ID, err)
}

func MCPCloneHandler(w http.ResponseWriter, r *http.Request) {
	var definition crmsh.Clone
	if decodeMCPConfigure(w, r, "clone", &definition) {
		err := crmsh.ConfigureClone(crmOperationContext(r.Context()), definition)
		writeMCPConfigure(w, "clone", definition.ID, err)
	}
}

func MCPGroupHandler(w http.ResponseWriter, r *http.Request) {
	var definition crmsh.Group
	if decodeMCPConfigure(w, r, "group", &definition) {
		err := crmsh.ConfigureGroup(crmOperationContext(r.Context()), definition)
		writeMCPConfigure(w, "group", definition.ID, err)
	}
}

func MCPTagHandler(w http.ResponseWriter, r *http.Request) {
	var definition crmsh.Tag
	if decodeMCPConfigure(w, r, "tag", &definition) {
		err := crmsh.ConfigureTag(crmOperationContext(r.Context()), definition)
		writeMCPConfigure(w, "tag", definition.ID, err)
	}
}

func MCPAlertHandler(w http.ResponseWriter, r *http.Request) {
	var definition crmsh.Alert
	if decodeMCPConfigure(w, r, "alert", &definition) {
		err := crmsh.ConfigureAlert(crmOperationContext(r.Context()), definition)
		writeMCPConfigure(w, "alert", definition.ID, err)
	}
}

// MCPDeleteHandler binds the expected object type to a route.
func MCPDeleteHandler(kind string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var request struct {
			ID string `json:"id"`
		}
		if !decodeMCPConfigure(w, r, kind, &request) {
			return
		}
		err := crmsh.ConfigureDelete(crmOperationContext(r.Context()), kind, request.ID)
		switch {
		case errors.Is(err, crmsh.ErrObjectNotFound):
			http.Error(w, err.Error(), http.StatusNotFound)
		case errors.Is(err, crmsh.ErrResourceRunning):
			http.Error(w, "A resource targeted by this deletion is still running. Stop it before retrying.", http.StatusConflict)
		case err != nil && !errors.Is(err, crmsh.ErrInvalidResourceDefinition):
			log.Printf("MCP delete %s: %v", kind, err)
			http.Error(w, "Failed to delete "+kind, http.StatusInternalServerError)
		default:
			writeMCPConfigure(w, kind, request.ID, err)
		}
	}
}
