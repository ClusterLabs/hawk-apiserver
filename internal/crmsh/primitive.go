package crmsh

import (
	"context"
	"encoding/xml"
	"errors"
	"fmt"
	"os/exec"
	"sort"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
)

type primitivePair struct {
	ID    string     `xml:"id,attr"`
	Name  string     `xml:"name,attr"`
	Value string     `xml:"value,attr"`
	Other []xml.Attr `xml:",any,attr"`
}

type primitiveAttributes struct {
	XMLName xml.Name
	ID      string          `xml:"id,attr"`
	Other   []xml.Attr      `xml:",any,attr"`
	Pairs   []primitivePair `xml:"nvpair"`
	Rules   []struct{}      `xml:",any"`
}

type primitiveOp struct {
	XMLName xml.Name   `xml:"op"`
	ID      string     `xml:"id,attr"`
	Name    string     `xml:"name,attr"`
	Attrs   []xml.Attr `xml:",any,attr"`
}

type primitiveXML struct {
	XMLName     xml.Name              `xml:"primitive"`
	ID          string                `xml:"id,attr"`
	Class       string                `xml:"class,attr"`
	Provider    string                `xml:"provider,attr"`
	Type        string                `xml:"type,attr"`
	Template    string                `xml:"template,attr"`
	Params      []primitiveAttributes `xml:"instance_attributes"`
	Meta        []primitiveAttributes `xml:"meta_attributes"`
	Utilization []primitiveAttributes `xml:"utilization"`
	Operations  []primitiveOp         `xml:"operations>op"`
}

type PrimitiveDetails struct {
	Primitive
	Template string `json:"template,omitempty"`
	XML      string `json:"xml"`
}

// PrimitiveUpdate merges the supplied attributes and updates named operation IDs.
type PrimitiveUpdate struct {
	ID          string                       `json:"id"`
	Params      map[string]string            `json:"params,omitempty"`
	Meta        map[string]string            `json:"meta,omitempty"`
	Utilization map[string]string            `json:"utilization,omitempty"`
	Operations  map[string]map[string]string `json:"operations,omitempty"`
}

func primitiveXPath(id string) string {
	return "/cib/configuration/resources//primitive[@id='" + id + "']"
}

func readPrimitive(ctx context.Context, run cibadmin.Runner, id string) (primitiveXML, []byte, error) {
	if err := validateIdentifiers(id); err != nil {
		return primitiveXML{}, nil, invalidDefinition(err)
	}
	raw, err := run.QueryXPath(ctx, primitiveXPath(id))
	if err != nil {
		return primitiveXML{}, nil, primitiveReadError(id, err)
	}
	var definition primitiveXML
	if err := xml.Unmarshal(raw, &definition); err != nil {
		return primitiveXML{}, nil, fmt.Errorf("decode primitive: %w", err)
	}
	return definition, raw, nil
}

func primitiveReadError(id string, err error) error {
	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) && exitErr.ExitCode() == 105 {
		return fmt.Errorf("%w: primitive %q", ErrObjectNotFound, id)
	}
	return err
}

// GetPrimitive returns the configured primitive, including the XML for advanced fields.
func GetPrimitive(ctx context.Context, run cibadmin.Runner, id string) (PrimitiveDetails, error) {
	def, raw, err := readPrimitive(ctx, run, id)
	if err != nil {
		return PrimitiveDetails{}, err
	}
	agent := def.Class + ":" + def.Type
	if def.Provider != "" {
		agent = def.Class + ":" + def.Provider + ":" + def.Type
	}
	if def.Class == "" {
		agent = ""
	}
	details := PrimitiveDetails{
		Primitive: Primitive{ID: def.ID, Agent: agent, Params: simplePrimitiveValues(def.Params),
			Meta: simplePrimitiveValues(def.Meta), Utilization: simplePrimitiveValues(def.Utilization)},
		Template: def.Template,
		XML:      string(raw),
	}
	for _, op := range def.Operations {
		attrs := map[string]string{"id": op.ID}
		for _, attr := range op.Attrs {
			attrs[attr.Name.Local] = attr.Value
		}
		details.Operations = append(details.Operations, AgentOperation{Name: op.Name, Attributes: attrs})
	}
	return details, nil
}

func simplePrimitiveValues(sets []primitiveAttributes) map[string]string {
	if len(sets) != 1 || len(sets[0].Other) != 0 || len(sets[0].Rules) != 0 {
		return nil
	}
	values := make(map[string]string, len(sets[0].Pairs))
	for _, pair := range sets[0].Pairs {
		if _, duplicate := values[pair.Name]; duplicate || pair.ID == "" || len(pair.Other) != 0 {
			return nil
		}
		values[pair.Name] = pair.Value
	}
	return values
}

func primitiveAttributePatch(id, name string, sets []primitiveAttributes, values map[string]string) (*primitiveAttributes, error) {
	if len(values) == 0 {
		return nil, nil
	}
	patch := &primitiveAttributes{XMLName: xml.Name{Local: name}, ID: id + "-" + name}
	pairIDs := make(map[string]string)
	if len(sets) != 0 {
		if simplePrimitiveValues(sets) == nil || sets[0].ID == "" {
			return nil, invalidDefinition(fmt.Errorf("%s contains multiple, conditional, or referenced attribute sets", name))
		}
		patch.ID = sets[0].ID
		for _, pair := range sets[0].Pairs {
			pairIDs[pair.Name] = pair.ID
		}
	}
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	for _, key := range keys {
		if err := validateIdentifiers(key); err != nil {
			return nil, invalidDefinition(err)
		}
		pairID := pairIDs[key]
		if pairID == "" {
			pairID = patch.ID + "-" + key
		}
		patch.Pairs = append(patch.Pairs, primitivePair{ID: pairID, Name: key, Value: values[key]})
	}
	return patch, nil
}

// UpdatePrimitive applies one scoped CIB patch while preserving unspecified fields.
func UpdatePrimitive(ctx context.Context, run cibadmin.Runner, update PrimitiveUpdate) error {
	if len(update.Params)+len(update.Meta)+len(update.Utilization)+len(update.Operations) == 0 {
		return invalidDefinition(errors.New("at least one primitive change is required"))
	}
	def, _, err := readPrimitive(ctx, run, update.ID)
	if err != nil {
		return err
	}
	patch := struct {
		XMLName     xml.Name             `xml:"primitive"`
		ID          string               `xml:"id,attr"`
		Params      *primitiveAttributes `xml:"instance_attributes,omitempty"`
		Meta        *primitiveAttributes `xml:"meta_attributes,omitempty"`
		Utilization *primitiveAttributes `xml:"utilization,omitempty"`
		Operations  *struct {
			Ops []primitiveOp `xml:"op"`
		} `xml:"operations,omitempty"`
	}{ID: update.ID}
	for _, section := range []struct {
		name   string
		sets   []primitiveAttributes
		values map[string]string
		dest   **primitiveAttributes
	}{
		{"instance_attributes", def.Params, update.Params, &patch.Params},
		{"meta_attributes", def.Meta, update.Meta, &patch.Meta},
		{"utilization", def.Utilization, update.Utilization, &patch.Utilization},
	} {
		*section.dest, err = primitiveAttributePatch(update.ID, section.name, section.sets, section.values)
		if err != nil {
			return err
		}
	}
	if len(update.Operations) > 0 {
		patch.Operations = &struct {
			Ops []primitiveOp `xml:"op"`
		}{}
		for opID, values := range update.Operations {
			var existing primitiveOp
			for _, op := range def.Operations {
				if op.ID == opID {
					existing = op
					break
				}
			}
			if existing.ID == "" || len(values) == 0 {
				return invalidDefinition(fmt.Errorf("operation %q must exist and have changes", opID))
			}
			op := primitiveOp{ID: opID, Name: existing.Name}
			for key, value := range values {
				switch key {
				case "timeout", "on-fail", "enabled", "start-delay", "requires", "record-pending", "description":
					op.Attrs = append(op.Attrs, xml.Attr{Name: xml.Name{Local: key}, Value: value})
				default:
					return invalidDefinition(fmt.Errorf("operation attribute %q cannot be updated", key))
				}
			}
			sort.Slice(op.Attrs, func(i, j int) bool { return op.Attrs[i].Name.Local < op.Attrs[j].Name.Local })
			patch.Operations.Ops = append(patch.Operations.Ops, op)
		}
		sort.Slice(patch.Operations.Ops, func(i, j int) bool {
			return patch.Operations.Ops[i].ID < patch.Operations.Ops[j].ID
		})
	}
	payload, err := xml.Marshal(patch)
	if err != nil {
		return err
	}
	_, err = run.ModifyXPath(ctx, primitiveXPath(update.ID), string(payload))
	return primitiveReadError(update.ID, err)
}
