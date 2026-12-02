package crmsh

import (
	"context"
	"encoding/xml"
	"errors"
	"fmt"
	"os/exec"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
)

// LocationDetails contains the current values of a configured location constraint.
type LocationDetails struct {
	ID         string `json:"id"`
	ResourceID string `json:"resource_id,omitempty"`
	Node       string `json:"node,omitempty"`
	Score      string `json:"score,omitempty"`
	Editable   bool   `json:"editable"`
	XML        string `json:"xml,omitempty"`
}

// GetLocation reads a location constraint by configuration ID.
func GetLocation(ctx context.Context, run cibadmin.Runner, id string) (LocationDetails, error) {
	if err := validateIdentifiers(id); err != nil {
		return LocationDetails{}, fmt.Errorf("%w: %v", ErrInvalidLocation, err)
	}
	raw, err := run.QueryXPath(ctx, locationXPath(id))
	if err != nil {
		var exitErr *exec.ExitError
		if errors.As(err, &exitErr) && exitErr.ExitCode() == 105 {
			return LocationDetails{}, fmt.Errorf("%w: location %q", ErrObjectNotFound, id)
		}
		return LocationDetails{}, err
	}

	var definition struct {
		XMLName    xml.Name   `xml:"rsc_location"`
		ID         string     `xml:"id,attr"`
		ResourceID string     `xml:"rsc,attr"`
		Node       string     `xml:"node,attr"`
		Score      string     `xml:"score,attr"`
		OtherAttrs []xml.Attr `xml:",any,attr"`
		Children   []struct{} `xml:",any"`
	}
	if err := xml.Unmarshal(raw, &definition); err != nil {
		return LocationDetails{}, fmt.Errorf("decode location constraint: %w", err)
	}

	details := LocationDetails{ID: definition.ID, ResourceID: definition.ResourceID, Node: definition.Node, Score: definition.Score}
	details.Editable = details.ResourceID != "" && details.Node != "" && details.Score != "" &&
		len(definition.OtherAttrs) == 0 && len(definition.Children) == 0
	if !details.Editable {
		details.XML = string(raw)
	}
	return details, nil
}

func locationXPath(id string) string {
	return "/cib/configuration/constraints/rsc_location[@id='" + id + "']"
}
