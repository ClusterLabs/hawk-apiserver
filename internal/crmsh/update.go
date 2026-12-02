package crmsh

import (
	"context"
	"encoding/xml"
	"errors"
	"os/exec"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
)

// ErrLocationNotUpdatable identifies a missing or non-simple location constraint.
var ErrLocationNotUpdatable = errors.New("no simple location constraint with that ID")

// UpdateLocation replaces an existing simple location constraint in the CIB.
// The XPath limits the write to a node-and-score constraint without extra fields.
func UpdateLocation(ctx context.Context, run cibadmin.Runner, location Location) error {
	score, err := locationScore(location)
	if err != nil {
		return err
	}
	definition := struct {
		XMLName    xml.Name `xml:"rsc_location"`
		ID         string   `xml:"id,attr"`
		ResourceID string   `xml:"rsc,attr"`
		Node       string   `xml:"node,attr"`
		Score      string   `xml:"score,attr"`
	}{
		ID: location.ID, ResourceID: location.ResourceID, Node: location.Node, Score: score,
	}
	payload, err := xml.Marshal(definition)
	if err != nil {
		return err
	}

	xpath := locationXPath(location.ID) + "[@rsc and @node and @score and count(@*)=4 and not(*)]"
	_, err = run.ReplaceXPath(ctx, xpath, string(payload))
	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) && exitErr.ExitCode() == 105 {
		return ErrLocationNotUpdatable
	}
	return err
}
