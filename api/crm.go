package api

import (
	"bytes"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os/exec"
	"regexp"
	"sort"
	"strconv"
	"strings"

	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

/***************************
 * crm status --as-xml
 ***************************/
type CrmStatus struct {
	XMLName   xml.Name   `xml:"crm_mon"`
	Nodes     []CrmNode  `xml:"nodes>node"`
	Resources []CrmRsc   `xml:"resources>resource"`
	Clones    []CrmClone `xml:"resources>clone"`
	Groups    []CrmGroup `xml:"resources>group"`
}

type CrmNode struct {
	Name             string `xml:"name,attr"`
	ID               string `xml:"id,attr"`
	Online           bool   `xml:"online,attr"`
	Standby          bool   `xml:"standby,attr"`
	StandbyOnFail    bool   `xml:"standby_onfail,attr"`
	Maintenance      bool   `xml:"maintenance,attr"`
	Pending          bool   `xml:"pending,attr"`
	Unclean          bool   `xml:"unclean,attr"`
	Health           string `xml:"health,attr"`
	FeatureSet       string `xml:"feature_set,attr"`
	Shutdown         bool   `xml:"shutdown,attr"`
	ExpectedUp       bool   `xml:"expected_up,attr"`
	IsDC             bool   `xml:"is_dc,attr"`
	ResourcesRunning int    `xml:"resources_running,attr"`
	Type             string `xml:"type,attr"`
}

type CrmRsc struct {
	ID             string       `xml:"id,attr"`
	ResourceAgent  string       `xml:"resource_agent,attr"`
	Role           string       `xml:"role,attr"`
	TargetRole     string       `xml:"target_role,attr"`
	Active         bool         `xml:"active,attr"`
	Orphaned       bool         `xml:"orphaned,attr"`
	Blocked        bool         `xml:"blocked,attr"`
	Maintenance    bool         `xml:"maintenance,attr"`
	Managed        bool         `xml:"managed,attr"`
	Faield         bool         `xml:"failed,attr"`
	FailureIgnored bool         `xml:"failure_ignored,attr"`
	NodesRunningOn int          `xml:"nodes_running_on,attr"`
	Nodes          []CrmRscNode `xml:"node"`
}

type CrmGroup struct {
	ID          string   `xml:"id,attr"`
	Maintenance bool     `xml:"maintenance,attr"`
	Managed     bool     `xml:"managed,attr"`
	Disabled    bool     `xml:"disabled,attr"`
	Resources   []CrmRsc `xml:"resource"`
}

type CrmClone struct {
	ID             string     `xml:"id,attr"`
	MultiState     bool       `xml:"multi_state,attr"`
	Unique         bool       `xml:"unique,attr"`
	Maintenance    bool       `xml:"maintenance,attr"`
	Managed        bool       `xml:"managed,attr"`
	Disabled       bool       `xml:"disabled,attr"`
	Failed         bool       `xml:"failed,attr"`
	FailureIgnored bool       `xml:"failure_ignored,attr"`
	TargetRole     string     `xml:"target_role,attr"`
	Resources      []CrmRsc   `xml:"resource"`
	Groups         []CrmGroup `xml:"group" json:",omitempty"`
}

type CrmRscNode struct {
	Name   string `xml:"name,attr"`
	ID     string `xml:"id,attr"`
	Cached bool   `xml:"cached,attr"`
}

func GetCrmStatus() (CrmStatus, int, error) {
	cmd := loggedClusterCommand("crm", "status", "--as-xml")

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	output, err := cmd.Output()
	if err != nil {
		stderrText := stderr.String()
		pacemakerRC := 0

		re := regexp.MustCompile(`\brc=(\d+)\b`)
		if match := re.FindStringSubmatch(stderrText); match != nil {
			rc, conversionErr := strconv.Atoi(match[1])
			if conversionErr == nil {
				pacemakerRC = rc
			}
		}

		// Fallback
		if pacemakerRC == 0 && strings.Contains(strings.ToLower(stderrText), "not connected") {
			pacemakerRC = 102
		}

		return CrmStatus{}, pacemakerRC, fmt.Errorf(
			"crm status failed: %w: %s",
			err,
			strings.TrimSpace(stderrText),
		)
	}

	var crm CrmStatus
	if err := xml.Unmarshal(output, &crm); err != nil {
		return CrmStatus{}, 0, err
	}

	return crm, 0, nil
}

type CrmResourceRow struct {
	ID          string
	Type        string
	Node        string
	Status      string
	Maintenance bool
}

// flatten the CrmStatus for the easier UI
func ToCrmResourceRows(crm CrmStatus) []CrmResourceRow {
	var rows []CrmResourceRow
	for _, rsc := range crm.Resources {
		nodeName := ""
		if len(rsc.Nodes) > 0 {
			nodeName = rsc.Nodes[0].Name
		}
		rows = append(rows, CrmResourceRow{
			ID:          rsc.ID,
			Type:        rsc.ResourceAgent,
			Node:        nodeName,
			Status:      rsc.Role,
			Maintenance: rsc.Maintenance,
		})
	}
	return rows
}

var cachedRaClasses map[string]map[string][]string
var raClassesFetched bool

func RaClassesHandler(w http.ResponseWriter, r *http.Request) {
	if raClassesFetched {
		/* crm ra classes is too slow,
		 * return the cached result if exists.
		 * TODO: implement the cache update */
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"RaClasses": cachedRaClasses})
		return
	}

	cmd := loggedClusterCommand("/usr/sbin/crm", "ra", "classes")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	out, err := cmd.Output()
	if err != nil {
		http.Error(w, stderr.String(), http.StatusInternalServerError)
		log.Printf("[RaClassesHandler] crm ra classes: %v", err)
		return
	}

	// Split output into lines and remove empty ones
	lines := strings.Split(string(out), "\n")
	raClasses := make(map[string]map[string][]string)

	for _, line := range lines {
		line = strings.TrimSpace(line)
		if line == "" {
			continue
		}

		// Split by "/" and keep both parts
		parts := strings.SplitN(line, "/", 2)
		raClass := strings.TrimSpace(parts[0])
		raClasses[raClass] = make(map[string][]string)

		if len(parts) > 1 { // ocf
			providersList := strings.Fields(parts[1])
			for _, providerName := range providersList { // heartbeat, pacemaker, suse
				agents, err := getRaAgents(raClass, providerName)
				if err != nil {
					http.Error(w, stderr.String(), http.StatusInternalServerError)
					return
				}

				raClasses[raClass][providerName] = agents
			}
		} else { // stonith, systemd
			agents, err := getRaAgents(raClass, "")
			if err != nil {
				http.Error(w, stderr.String(), http.StatusInternalServerError)
				return
			}
			raClasses[raClass][""] = agents
		}
	}

	cachedRaClasses = raClasses
	raClassesFetched = true

	data := map[string]any{"RaClasses": raClasses}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(data)
}

func getRaAgents(raClass string, raProvider string) ([]string, error) {
	var cmd *exec.Cmd
	// when stonith or systemd classes --> raProvider is empty
	cmd = loggedClusterCommand("/usr/sbin/crm", "ra", "list", raClass, raProvider)

	var stderr bytes.Buffer
	cmd.Stderr = &stderr

	out, err := cmd.Output()
	if err != nil {
		log.Printf("[getRaAgents] crm ra list: %v", err)
		return nil, err
	}

	agents := strings.Fields(string(out))

	return agents, nil
}

func NodeMaintenanceOnHandler(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[NodeMaintenanceOnHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.NodeMaintenance(crmOperationContext(r.Context()), true, nodeName),
		fmt.Sprintf("Node %s is in maintenance mode", nodeName),
	)
}

func NodeMaintenanceOffHandler(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[NodeMaintenanceOffHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.NodeMaintenance(crmOperationContext(r.Context()), false, nodeName),
		fmt.Sprintf("Node %s is no more in maintenance mode", nodeName),
	)
}

func NodeStandbyOnHandler(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[NodeStandbyOnHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.NodeStandby(crmOperationContext(r.Context()), true, crmsh.StandbyOptions{Nodes: []string{nodeName}}),
		fmt.Sprintf("Node %s is in standby mode", nodeName),
	)
}

func NodeStandbyOffHandler(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[NodeStandbyOffHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.NodeStandby(crmOperationContext(r.Context()), false, crmsh.StandbyOptions{Nodes: []string{nodeName}}), "Node is online")
}

func NodeFenceHandler(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[NodeStandbyOffHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.NodeFence(crmOperationContext(r.Context()), nodeName), "Node is fenced")
}

func NodeClearstateHandler(w http.ResponseWriter, r *http.Request) {
	var nodeName string

	if err := json.NewDecoder(r.Body).Decode(&nodeName); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[NodeStandbyOffHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.NodeClearstate(crmOperationContext(r.Context()), nodeName), "Node is fenced")
}

func crmExecute(w http.ResponseWriter, crmArgs []string, successMessage string) {
	cmd := loggedClusterCommand("/usr/sbin/crm", crmArgs...)
	_, err := cmd.Output()
	writeCrmResult(w, err, successMessage)
}

func writeCrmResult(w http.ResponseWriter, err error, successMessage string) {
	if err != nil {
		http.Error(w, crmErrorText(err), http.StatusInternalServerError)
		log.Printf("crm command failed: %v", err)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]string{
		"status":  "ok",
		"message": successMessage,
	})
}

func PrimitiveCreateHandler(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", "POST")
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	// TODO: before creating the primitive try creating it in the shadow-cib
	var frontendPrimitive Primitive

	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(&frontendPrimitive); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveCreateHandler] JSON decode error: %v", err)
		return
	}

	createPrimitive(w, r, frontendPrimitive, runClusterConfigCommand, "/cib/live")
}

// Live and batch forms share validation and command construction. The caller
// supplies the CIB-scoped runner; this helper never selects the live cluster.
func createPrimitive(w http.ResponseWriter, r *http.Request, frontendPrimitive Primitive, run clusterConfigCommand, base string) {
	if !regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_.:-]*$`).MatchString(frontendPrimitive.ID) || frontendPrimitive.Class == "" || frontendPrimitive.Type == "" || (frontendPrimitive.Class == "ocf" && frontendPrimitive.Provider == "") {
		http.Error(w, "A valid Resource ID, Class and Type are required; OCF agents also require a Provider", http.StatusBadRequest)
		return
	}
	if frontendPrimitive.Parent != "" {
		createPrimitiveInGroup(w, r, frontendPrimitive, run, base)
		return
	}
	if _, err := crmsh.Runner(run).Execute(r.Context(), primitiveCreateArgs(frontendPrimitive), ""); err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok", "message": fmt.Sprintf("Created %s", frontendPrimitive.ID), "redirect": base + "/primitives/" + url.PathEscape(frontendPrimitive.ID) + "/edit?flash=created"})
}

func primitiveCreateArgs(frontendPrimitive Primitive) []string {
	log.Printf("Creating resource %s with fields: %+v\n", frontendPrimitive.ID, frontendPrimitive)

	raName := frontendPrimitive.Class + ":"
	if frontendPrimitive.Provider != "" {
		raName += frontendPrimitive.Provider + ":"
	}
	raName += frontendPrimitive.Type

	args := []string{"configure", "primitive", frontendPrimitive.ID, raName}
	if len(frontendPrimitive.InstanceAttributes.NVPairs) > 0 {
		args = append(args, "params")
	}

	// Parameters
	for _, nvpair := range frontendPrimitive.InstanceAttributes.NVPairs {
		args = append(args, fmt.Sprintf("%s=%s", nvpair.Name, nvpair.Value))
	}

	// Operations
	for _, op := range frontendPrimitive.Operations {
		args = append(args, "op", op.Name)
		if op.Description != "" {
			args = append(args, "description="+op.Description)
		}
		if op.Enabled != "" {
			args = append(args, "enabled="+op.Enabled)
		}
		if op.Interval != "" {
			args = append(args, "interval="+op.Interval)
		}
		if op.IntervalOrigin != "" {
			args = append(args, "interval-origin="+op.IntervalOrigin)
		}
		if op.OnFail != "" {
			args = append(args, "on-fail="+op.OnFail)
		}
		if op.RecordPending != "" {
			args = append(args, "record-pending="+op.RecordPending)
		}
		if op.Requires != "" {
			args = append(args, "requires="+op.Requires)
		}
		if op.Role != "" {
			args = append(args, "role="+op.Role)
		}
		if op.StartDelay != "" {
			args = append(args, "start-delay="+op.StartDelay)
		}
		if op.Timeout != "" {
			args = append(args, "timeout="+op.Timeout)
		}
		// crmsh treats depth as an instance attribute, which must follow op attributes.
		if op.Depth != "" {
			args = append(args, "depth="+op.Depth)
		}
	}

	// Meta Attributes
	metaStarted := false
	for _, nvpair := range frontendPrimitive.MetaAttributes.NVPairs {
		// skip empty values like target-role="" (which happens in the test_copy_primitive)
		if nvpair.Value == "" {
			continue
		}
		if !metaStarted {
			args = append(args, "meta")
			metaStarted = true
		}
		args = append(args, fmt.Sprintf("%s=%s", nvpair.Name, nvpair.Value))
	}

	if len(frontendPrimitive.Utilizations) > 0 {
		args = append(args, "utilization")
		for _, pair := range frontendPrimitive.Utilizations {
			args = append(args, fmt.Sprintf("%s=%s", pair.Name, pair.Value))
		}
	}
	return args
}

func CloneCreateHandler(w http.ResponseWriter, r *http.Request) {
	if !groupFetchMethod(w, r) {
		return
	}
	var clone Clone
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(&clone); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}
	createClone(w, r, clone, GetCIB, runClusterConfigCommand, "/cib/live")
}

func createClone(w http.ResponseWriter, r *http.Request, clone Clone,
	readCIB func() (CIB, int, error), run clusterConfigCommand, base string) {
	if clone.ChildResource == "" && len(clone.Primitives) > 0 {
		clone.ChildResource = clone.Primitives[0].ID
	}
	if !regexp.MustCompile(`^[a-zA-Z0-9_-]+$`).MatchString(clone.ID) || clone.ChildResource == "" {
		http.Error(w, "A valid Clone ID and child resource are required", http.StatusBadRequest)
		return
	}
	cib, _, err := readCIB()
	if err != nil {
		http.Error(w, "Unable to read available children: "+err.Error(), 500)
		return
	}
	available := false
	for _, child := range cloneChildren(cib) {
		if child == clone.ChildResource {
			available = true
			break
		}
	}
	if !available || clone.ID == clone.ChildResource {
		http.Error(w, "Child is no longer available: "+clone.ChildResource, http.StatusConflict)
		return
	}
	if _, err := crmsh.Runner(run).Execute(r.Context(), cloneCreateArgs(clone), ""); err != nil {
		http.Error(w, "Unable to create: "+err.Error(), http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok", "message": "Created " + clone.ID, "redirect": base + "/clones/" + url.PathEscape(clone.ID) + "/edit?flash=created"})
}

func cloneCreateArgs(clone Clone) []string {
	args := []string{"configure", "clone", clone.ID, clone.ChildResource}
	metaStarted := false
	for _, pair := range clone.MetaAttributes.NVPairs {
		if pair.Value == "" {
			continue
		}
		if !metaStarted {
			args = append(args, "meta")
			metaStarted = true
		}
		args = append(args, pair.Name+"="+pair.Value)
	}
	return args
}

func ResourceDeleteHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveDeleteHandler] JSON decode error: %v", err)
		return
	}

	crmExecute(w, []string{"--force", "configure", "delete", ResourceID},
		fmt.Sprintf("Primitive %s deleted", ResourceID),
	)
}

func ResourceStartHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveStartHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourceStart(crmOperationContext(r.Context()), ResourceID),
		fmt.Sprintf("Primitive %s started", ResourceID),
	)
}

func ResourceStopHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveStopHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourceStop(crmOperationContext(r.Context()), ResourceID),
		fmt.Sprintf("Primitive %s stopped", ResourceID),
	)
}

func ClonePromoteHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveStartHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourcePromote(crmOperationContext(r.Context()), ResourceID),
		fmt.Sprintf("Primitive %s promoted", ResourceID),
	)
}

func CloneDemoteHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveStartHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourceDemote(crmOperationContext(r.Context()), ResourceID),
		fmt.Sprintf("Primitive %s demoted", ResourceID),
	)
}

func ResourceMaintenanceOnHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveMaintenanceOnHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourceMaintenance(crmOperationContext(r.Context()), ResourceID, true),
		fmt.Sprintf("Primitive %s is in maintenance mode", ResourceID),
	)
}

func ResourceMaintenanceOffHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveStartHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourceMaintenance(crmOperationContext(r.Context()), ResourceID, false),
		fmt.Sprintf("Primitive %s is no more in maintenance mode", ResourceID),
	)
}

func ResourceMigrateHandler(w http.ResponseWriter, r *http.Request) {
	var pair struct {
		ResourceID  string `json:"ResourceID"`
		Destination string `json:"Destination"`
	}

	if err := json.NewDecoder(r.Body).Decode(&pair); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveMigrateHandler] JSON decode error: %v", err)
		return
	}

	// Destination can be emtpy (Migrate resource --> "Away from current node")
	writeCrmResult(w, crmsh.ResourceMove(crmOperationContext(r.Context()), pair.ResourceID, crmsh.PlacementOptions{Node: pair.Destination, Force: true}),
		fmt.Sprintf("Primitive %s is migrated", pair.ResourceID),
	)
}

func ResourceCleanupHandler(w http.ResponseWriter, r *http.Request) {
	var pair struct {
		ResourceID  string `json:"ResourceID"`
		Destination string `json:"Destination"`
	}

	if err := json.NewDecoder(r.Body).Decode(&pair); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveCleanupHandler] JSON decode error: %v", err)
		return
	}

	if strings.TrimSpace(pair.ResourceID) == "" {
		http.Error(w, "Resource ID is required", http.StatusBadRequest)
		return
	}
	writeCrmResult(w, crmsh.ResourceCleanup(crmOperationContext(r.Context()), crmsh.ResourceSelection{ResourceID: pair.ResourceID, Node: pair.Destination}, false),
		fmt.Sprintf("Primitive %s is cleaned up", pair.ResourceID),
	)
}

func ResourceClearHandler(w http.ResponseWriter, r *http.Request) {
	var ResourceID string

	if err := json.NewDecoder(r.Body).Decode(&ResourceID); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[PrimitiveClearHandler] JSON decode error: %v", err)
		return
	}

	writeCrmResult(w, crmsh.ResourceClear(crmOperationContext(r.Context()), ResourceID),
		fmt.Sprintf("Primitive %s is cleared", ResourceID),
	)
}

func FetchCrmStatus(w http.ResponseWriter, r *http.Request) {
	status, ok := readCrmStatus(w)
	if ok {
		writeCrmStatus(w, status)
	}
}

func readCrmStatus(w http.ResponseWriter) (CrmStatus, bool) {
	status, pacemakerRC, err := GetCrmStatus()
	if err == nil {
		return status, true
	}
	if pacemakerRC == 102 {
		http.Error(w, "Pacemaker cluster is offline: "+err.Error(), http.StatusServiceUnavailable)
	} else {
		http.Error(w, "Failed to get crm status: "+err.Error(), http.StatusInternalServerError)
	}
	return CrmStatus{}, false
}

func writeCrmStatus(w http.ResponseWriter, status any) {
	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(status); err != nil {
		log.Printf("[FetchCrmStatus] JSON encode error: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}

func FetchPrimitiveClasses(w http.ResponseWriter, r *http.Request) {
	cmd := loggedClusterCommand("crm", "ra", "classes")
	out, err := cmd.Output()
	if err != nil {
		http.Error(w, "Failed to run 'crm ra classes'", http.StatusInternalServerError)
		log.Printf("[FetchResourceClasses] Command error: %v", err)
		return
	}

	lines := strings.Split(string(out), "\n")
	var classes []string

	for _, line := range lines {
		fields := strings.Fields(line)
		if len(fields) == 0 {
			continue
		}

		class := fields[0]
		// If second field is "/", it's the ocf line: `ocf / heartbeat ...`
		if len(fields) >= 2 && fields[1] == "/" {
			classes = append(classes, class)
		} else if len(fields) == 1 {
			// E.g., lines like "stonith" or "systemd"
			classes = append(classes, class)
		}
	}

	var content SelectContent
	for _, class := range classes {
		content.Options = append(content.Options, SelectOption{Name: class})
	}

	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(content); err != nil {
		log.Printf("[FetchResourceClasses] JSON encode error: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}

func FetchPrimitiveProviders(w http.ResponseWriter, r *http.Request) {
	var request struct {
		Class string `json:"Class"`
	}
	if err := json.NewDecoder(r.Body).Decode(&request); err != nil {
		http.Error(w, "Invalid request: missing class", http.StatusBadRequest)
		log.Printf("[FetchResourceProviders] JSON decode error: %v", err)
		return
	}

	if request.Class == "" {
		http.Error(w, "Missing required 'Class' field when quering provider", http.StatusBadRequest)
		return
	}

	cmd := loggedClusterCommand("crm", "ra", "classes")
	out, err := cmd.Output()
	if err != nil {
		http.Error(w, "Failed to run 'crm ra classes'", http.StatusInternalServerError)
		log.Printf("[FetchResourceProviders] Command error: %v", err)
		return
	}

	lines := strings.Split(string(out), "\n")
	var providers []string

	for _, line := range lines {
		tokens := strings.Fields(line)
		if len(tokens) >= 3 && tokens[1] == "/" && tokens[0] == request.Class {
			providers = tokens[2:]
			break
		}
	}

	var content SelectContent
	for _, p := range providers {
		content.Options = append(content.Options, SelectOption{Name: p})
	}

	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(content); err != nil {
		log.Printf("[FetchResourceProviders] JSON encode error: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}

func FetchPrimitiveTypes(w http.ResponseWriter, r *http.Request) {
	var input struct {
		Class    string `json:"Class"`
		Provider string `json:"Provider"`
	}

	if err := json.NewDecoder(r.Body).Decode(&input); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		log.Printf("[FetchResourceTypes] JSON decode error: %v", err)
		return
	}

	if input.Class == "" {
		http.Error(w, "Missing required 'Class' field when quering types", http.StatusBadRequest)
		return
	}

	cmd := loggedClusterCommand("crm", "ra", "list", input.Class, input.Provider)
	out, err := cmd.Output()
	if err != nil {
		log.Printf("[FetchResourceTypes] crm ra list error: %v", err)
		http.Error(w, "Failed to list resource types: "+err.Error(), http.StatusInternalServerError)
		return
	}

	// Split by any whitespace and filter out empty entries
	lines := strings.Fields(string(out))

	var content SelectContent
	for _, t := range lines {
		content.Options = append(content.Options, SelectOption{Name: t})
	}

	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(content); err != nil {
		log.Printf("Failed to encode resource types: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}

// Match Ruby CloneHelper: top-level primitives and groups, never resources
// already contained by another group or clone.
func cloneChildren(cib CIB) []string {
	children := groupChildren(cib)
	for _, group := range cib.Configuration.Groups {
		children = append(children, group.ID)
	}
	sortResourceIDs(children)
	return children
}

func FetchChildResources(w http.ResponseWriter, r *http.Request) {
	cib, _, err := GetCIB()
	if err != nil {
		log.Printf("[FetchChildResources] Failed to get CIB: %v", err)
		http.Error(w, "Failed to get CIB resources: "+err.Error(), http.StatusInternalServerError)
		return
	}

	var content SelectContent
	for _, id := range cloneChildren(cib) {
		content.Options = append(content.Options, SelectOption{Name: id})
	}

	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(content); err != nil {
		log.Printf("[FetchChildResources] Failed to encode child resources: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}

func FetchDashboardHandler(w http.ResponseWriter, r *http.Request) {
	crmStatus, pacemakerRC, err := GetCrmStatus()
	if err != nil {
		if pacemakerRC == 102 {
			http.Error(w, "Pacemaker cluster is offline: "+err.Error(), http.StatusServiceUnavailable)
			return
		}
		http.Error(w, "Failed to get crm status: "+err.Error(), http.StatusInternalServerError)
		return
	}

	type DashboardNode struct {
		ID          string `json:"id"`
		Name        string `json:"name"`
		IsDC        bool   `json:"isDC"`
		Online      bool   `json:"online"`
		Maintenance bool   `json:"maintenance"`
		Standby     bool   `json:"standby"`
		EventsFound string `json:"eventsFound"`
	}

	type DashboardResource struct {
		Maintenance bool           `json:"maintenance"`
		Active      bool           `json:"active"`
		Name        string         `json:"name"`
		Roles       []ResourceRole `json:"roles"`
	}

	var result struct {
		ClusterDetails ClusterDetails      `json:"clusterDetails"`
		Nodes          []DashboardNode     `json:"nodes"`
		Resources      []DashboardResource `json:"resources"`
	}

	// 1. NODES
	result.ClusterDetails, pacemakerRC, err = GetClusterDetails()
	if err != nil {
		if pacemakerRC == 102 { // cluster offline
			log.Printf("[FetchDashboardHandler] cibadmin error, pacemaker is offline: %v", err)

			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusServiceUnavailable) // pacemakerRC 102 --> http 503
			if err := json.NewEncoder(w).Encode(result); err != nil {
				log.Printf("[FetchDashboardHandler] JSON encode error: %v", err)
			}
			return
		}

		log.Printf("[FetchDashboardHandler] cibadmin error: %v", err)
		http.Error(w, "Failed to get cluster details", http.StatusInternalServerError)
		return
	}

	result.Nodes = make([]DashboardNode, len(crmStatus.Nodes))
	for i, node := range crmStatus.Nodes {
		result.Nodes[i].ID = node.ID
		result.Nodes[i].Name = node.Name
		result.Nodes[i].Online = node.Online
		result.Nodes[i].Maintenance = node.Maintenance
		result.Nodes[i].Standby = node.Standby
		result.Nodes[i].IsDC = (result.ClusterDetails.DC == node.Name)
		result.Nodes[i].EventsFound, _, _ = GetFenceHistory(node.Name)
	}

	sort.Slice(result.Nodes, func(i, j int) bool {
		return result.Nodes[i].Name < result.Nodes[j].Name
	})

	// a hash map to get the right index of a node
	nodeIndexes := make(map[string]int, len(result.Nodes))
	for i, node := range result.Nodes {
		nodeIndexes[node.Name] = i
	}

	// 2. RESOURCES
	result.Resources = make([]DashboardResource, len(crmStatus.Resources)+len(crmStatus.Clones))

	resourceIndex := 0
	for _, primitive := range crmStatus.Resources {
		result.Resources[resourceIndex].Maintenance = primitive.Maintenance
		result.Resources[resourceIndex].Active = primitive.Active
		result.Resources[resourceIndex].Name = primitive.ID
		// one status for each node
		result.Resources[resourceIndex].Roles = make([]ResourceRole, len(crmStatus.Nodes))

		if primitive.Maintenance {
			// pass
		} else if primitive.NodesRunningOn == 0 {
			for j := range result.Resources[resourceIndex].Roles {
				result.Resources[resourceIndex].Roles[j] = ResourceStatusStopped
			}
		} else {
			// set the green circles for all primitive.Nodes (where the resource is running)
			for _, resourceNode := range primitive.Nodes {
				if nodeIndex, ok := nodeIndexes[resourceNode.Name]; ok {
					result.Resources[resourceIndex].Roles[nodeIndex] = ResourceStatusStarted
				}
			}

			// set the grey circle for all roles if the node is offline
			for _, node := range result.Nodes {
				if node.Online == false {
					if nodeIndex, ok := nodeIndexes[node.Name]; ok {
						result.Resources[resourceIndex].Roles[nodeIndex] = ResourceStatusOffline
					}
				}
			}
		}

		resourceIndex++
	}

	for _, clone := range crmStatus.Clones {
		result.Resources[resourceIndex].Maintenance = clone.Maintenance

		/* FIXME: there is no aggregated Active status of the Clone,
		 * each resource has it's own active status */
		result.Resources[resourceIndex].Active = !strings.EqualFold(clone.TargetRole, string(ResourceStatusStopped))

		result.Resources[resourceIndex].Name = clone.ID
		result.Resources[resourceIndex].Roles = make([]ResourceRole, len(crmStatus.Nodes))

		// if clone.target_role==stopped --> all resources are just stopped
		if strings.EqualFold(clone.TargetRole, string(ResourceStatusStopped)) {
			for i := range result.Resources[resourceIndex].Roles {
				result.Resources[resourceIndex].Roles[i] = ResourceStatusStopped
			}
		} else {
			for _, cloneResource := range clone.Resources {
				for _, cloneResourceNode := range cloneResource.Nodes {
					if nodeIndex, ok := nodeIndexes[cloneResourceNode.Name]; ok {
						// translate cib roles (Master --> promoted, Slave --> unpromoted)
						if strings.EqualFold(cloneResource.Role, string(ResourceStatusMaster)) {
							result.Resources[resourceIndex].Roles[nodeIndex] = ResourceStatusPromoted
						} else if strings.EqualFold(cloneResource.Role, string(ResourceStatusSlave)) {
							result.Resources[resourceIndex].Roles[nodeIndex] = ResourceStatusUnpromoted
						} else {
							result.Resources[resourceIndex].Roles[nodeIndex] = ResourceStatusDefault
						}
					}
				}
			}
		}

		resourceIndex++
	}

	sort.Slice(result.Resources, func(i, j int) bool {
		return result.Resources[i].Name < result.Resources[j].Name
	})

	w.Header().Set("Content-Type", "application/json")
	if err := json.NewEncoder(w).Encode(result); err != nil {
		log.Printf("[FetchDashboardHandler] JSON encode error: %v", err)
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
	}
}
