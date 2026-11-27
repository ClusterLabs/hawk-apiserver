package api

import "net/http"

func MCPResourceStatusHandler(w http.ResponseWriter, r *http.Request) {
	status, ok := readCrmStatus(w)
	if !ok {
		return
	}

	id := r.URL.Query().Get("resource_id")
	resources := make([]any, 0)
	add := func(candidateID string, resource any) {
		if id == "" || id == candidateID {
			resources = append(resources, resource)
		}
	}

	for _, resource := range status.Resources {
		add(resource.ID, resource)
	}
	for _, group := range status.Groups {
		if id == "" || id == group.ID {
			add(group.ID, group)
		} else {
			for _, resource := range group.Resources {
				add(resource.ID, resource)
			}
		}
	}
	for _, clone := range status.Clones {
		if id == "" || id == clone.ID {
			add(clone.ID, clone)
			continue
		}
		for _, resource := range clone.Resources {
			add(resource.ID, resource)
		}
		for _, group := range clone.Groups {
			if id == group.ID {
				add(group.ID, group)
			} else {
				for _, resource := range group.Resources {
					add(resource.ID, resource)
				}
			}
		}
	}
	if id != "" && len(resources) == 0 {
		http.NotFound(w, r)
		return
	}
	writeCrmStatus(w, map[string]any{"resources": resources})
}

func MCPNodeStatusHandler(w http.ResponseWriter, r *http.Request) {
	status, ok := readCrmStatus(w)
	if !ok {
		return
	}

	name := r.URL.Query().Get("node")
	nodes := make([]CrmNode, 0)
	for _, node := range status.Nodes {
		if name == "" || node.Name == name {
			nodes = append(nodes, node)
		}
	}
	if name != "" && len(nodes) == 0 {
		http.NotFound(w, r)
		return
	}
	writeCrmStatus(w, map[string]any{"nodes": nodes})
}
