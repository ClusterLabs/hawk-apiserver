package api

import (
	"context"
	"encoding/json"
	"log"
	"net/http"

	"github.com/ClusterLabs/hawk-apiserver/internal/pacemaker"
)

func GetFenceHistory(nodeName string) (string, int, error) {
	return pacemaker.FenceHistory(context.Background(), nodeName)
}

func FetchNodeFencingHistory(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[FetchNodeAttributes] JSON decode error: %v", err)
	}

	fenceHistory, pacemakerRC, err := GetFenceHistory(nodeName)

	if err != nil {
		if pacemakerRC == 102 {
			http.Error(w, "Pacemaker cluster is offline: "+err.Error(), http.StatusServiceUnavailable)
			return
		}
		http.Error(w, "Failed to fencing history: "+err.Error(), http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(fenceHistory); err != nil {
		log.Printf("[FetchFencingHistory] JSON encode error: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}
