package api

import (
	"context"
	"encoding/xml"
	"fmt"
	"net/http"
	"regexp"
	"strings"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
	"github.com/ClusterLabs/hawk-apiserver/internal/crmsh"
)

func BatchPrimitiveEditHandler(w http.ResponseWriter, r *http.Request) {
	if r.Method != "GET" && r.Method != "HEAD" {
		http.Error(w, "Method not allowed", 405)
		return
	}
	batch.mu.Lock()
	defer batch.mu.Unlock()
	servePrimitiveEdit(w, r, func() ([]ResourceRow, error) {
		cib, _, err := batch.readCIB(r.Context(), false)
		return cibResourceRows(cib), err
	})
}

func (b *batchBackend) primitiveFields(w http.ResponseWriter, r *http.Request, ctx context.Context, operation string) {
	run := func(ctx context.Context, name string, args []string, input string) ([]byte, error) {
		return b.run(ctx, false, name, args, input)
	}
	section := strings.Split(operation, "/")[1]
	clone := strings.HasPrefix(operation, "clone/")
	if clone && strings.HasSuffix(operation, "/fetch") {
		fetchCloneMetaAttributesUsing(w, r, func(id string) (FullPrimitive_CrmResourceMetadata, error) {
			metadata := FullPrimitive_CrmResourceMetadata{MetaAttributes: GetCloneDefaults()}
			if !primitiveID.MatchString(id) {
				return metadata, fmt.Errorf("Invalid clone ID")
			}
			err := enrichCloneMetaAttributesUsing(&metadata, id, cibadmin.Runner(run))
			return metadata, err
		})
		return
	}

	if strings.HasSuffix(operation, "/fetch") && section != "utilizations" {
		read := func(id, agent string) (FullPrimitive_CrmResourceMetadata, error) {
			return fetchFullPrimitiveUsing(id, agent, func(metadata *FullPrimitive_CrmResourceMetadata, id string) error {
				if id != "" && !primitiveID.MatchString(id) {
					return fmt.Errorf("Invalid resource ID")
				}
				return enrichPrimitiveMetadataUsing(metadata, id, func(name string, args []string) ([]byte, error) {
					return run(ctx, name, args, "")
				})
			})
		}
		switch section {
		case "params":
			FetchResourceParamsUsing(w, r, read)
		case "operations":
			FetchResourceOperationsUsing(w, r, read)
		case "meta-attributes":
			FetchResourceMetaAttributesUsing(w, r, read)
		}
		return
	}
	var input struct {
		Primitive
		CibObject string   `json:"CibObject"`
		NVPairs   []Nvpair `json:"nvpair"`
	}
	if !readBatchJSON(w, r, &input) {
		return
	}
	id := input.ID
	if section == "utilizations" {
		id = input.CibObject
	}
	if !primitiveID.MatchString(id) {
		batchError(w, 400, fmt.Errorf("Invalid resource ID"))
		return
	}
	resourceType := "primitive"
	if clone {
		resourceType = "clone"
	}
	xpath := "/cib/configuration/resources//" + resourceType + "[@id='" + id + "']"
	raw, err := cibadmin.Runner(run).QueryXPath(ctx, xpath)
	if err != nil {
		batchError(w, 404, err)
		return
	}
	if strings.HasSuffix(operation, "/fetch") {
		var primitive Primitive
		if err = xml.Unmarshal(raw, &primitive); err != nil {
			batchError(w, 500, err)
			return
		}
		batchJSON(w, primitive.Utilizations)
		return
	}
	var primitive groupXMLPart
	if err = xml.Unmarshal(raw, &primitive); err != nil {
		batchError(w, 500, err)
		return
	}
	var children struct {
		Items []groupXMLPart `xml:",any"`
	}
	if err = xml.Unmarshal([]byte("<primitive>"+primitive.Inner+"</primitive>"), &children); err != nil {
		batchError(w, 500, err)
		return
	}
	var element string
	var value any
	empty := false
	switch section {
	case "params":
		element = "instance_attributes"
		value = input.InstanceAttributes
		empty = len(input.InstanceAttributes.NVPairs) == 0
	case "meta-attributes":
		element = "meta_attributes"
		value = input.MetaAttributes
		empty = len(input.MetaAttributes.NVPairs) == 0
	case "operations":
		element = "operations"
		empty = len(input.Operations) == 0
		value = struct {
			XMLName xml.Name    `xml:"operations"`
			Ops     []Operation `xml:"op"`
		}{Ops: input.Operations}
	case "utilizations":
		element = "utilization"
		value = MetaAttribute{ID: id + "-utilization", NVPairs: input.NVPairs}
		empty = len(input.NVPairs) == 0
	}
	// Give new entries stable IDs while retaining IDs supplied by the shared controls.
	normalize := func(pairs []Nvpair) {
		for i := range pairs {
			if pairs[i].ID == "" {
				pairs[i].ID = id + "-" + element + "-" + pairs[i].Name
			}
		}
	}
	switch v := value.(type) {
	case InstanceAttribute:
		if v.ID == "" {
			v.ID = id + "-" + element
		}
		normalize(v.NVPairs)
		value = v
	case MetaAttribute:
		if v.ID == "" {
			v.ID = id + "-" + element
		}
		normalize(v.NVPairs)
		value = v
	}
	if section == "operations" {
		for i := range input.Operations {
			op := &input.Operations[i]
			if op.ID == "" {
				op.ID = fmt.Sprintf("%s-%s-%d", id, op.Name, i)
			}
		}
		value = struct {
			XMLName xml.Name    `xml:"operations"`
			Ops     []Operation `xml:"op"`
		}{Ops: input.Operations}
	}
	data, err := xml.Marshal(value)
	if err != nil {
		batchError(w, 400, err)
		return
	}
	// Marshal through an explicit element name, keeping unrelated XML intact.
	var wrapper groupXMLPart
	if err = xml.Unmarshal(data, &wrapper); err != nil {
		batchError(w, 400, err)
		return
	}
	wrapper.XMLName = xml.Name{Local: element}
	data, err = xml.Marshal(wrapper)
	if err != nil {
		batchError(w, 400, err)
		return
	}
	if section == "operations" {
		// The shared operation model does not include nested op_params. Live
		// updates merge operations; retain those children when replacing them here.
		var original struct {
			Operations []struct {
				ID    string `xml:"id,attr"`
				Inner string `xml:",innerxml"`
			} `xml:"operations>op"`
		}
		if err = xml.Unmarshal(raw, &original); err != nil {
			batchError(w, 500, err)
			return
		}
		type operationXML struct {
			Operation
			Inner string `xml:",innerxml"`
		}
		operations := make([]operationXML, 0, len(input.Operations))
		for _, op := range input.Operations {
			entry := operationXML{Operation: op}
			for _, old := range original.Operations {
				if old.ID == op.ID {
					entry.Inner = old.Inner
					break
				}
			}
			operations = append(operations, entry)
		}
		data, err = xml.Marshal(struct {
			XMLName xml.Name       `xml:"operations"`
			Ops     []operationXML `xml:"op"`
		}{Ops: operations})
		if err != nil {
			batchError(w, 500, err)
			return
		}
	}
	var inner strings.Builder
	for _, child := range children.Items {
		if child.XMLName.Local != element {
			encoded, e := xml.Marshal(child)
			if e != nil {
				batchError(w, 500, e)
				return
			}
			inner.Write(encoded)
		}
	}
	if !empty {
		inner.Write(data)
	}
	primitive.Inner = inner.String()
	data, err = xml.Marshal(primitive)
	if err != nil {
		batchError(w, 500, err)
		return
	}
	if _, err = cibadmin.Runner(run).ReplaceXPath(ctx, xpath, string(data)); err != nil {
		batchError(w, 500, err)
		return
	}
	batchJSON(w, map[string]string{"status": "ok", "message": "Updated " + id})
}

func primitiveAction(ctx context.Context, id, newID string, run clusterConfigCommand) (int, error) {
	if !primitiveID.MatchString(id) || (newID != "" && !primitiveID.MatchString(newID)) {
		return 400, fmt.Errorf("Invalid resource ID")
	}
	if _, err := cibadmin.Runner(run).QueryXPath(ctx, "/cib/configuration/resources//primitive[@id='"+id+"']"); err != nil {
		return 404, err
	}
	args := []string{"--force", "configure", "delete", id}
	if newID != "" {
		args = []string{"-D", "plain", "configure", "rename", id, newID}
	}
	_, err := crmsh.Runner(run).Execute(ctx, args, "")
	if err != nil {
		return 500, err
	}
	return 200, nil
}

var primitiveID = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_.:-]*$`)
