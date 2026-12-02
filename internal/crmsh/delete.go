package crmsh

import (
	"bytes"
	"context"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"strings"

	"github.com/ClusterLabs/hawk-apiserver/internal/cibadmin"
)

// ErrObjectNotFound indicates that the expected type and ID were absent.
var ErrObjectNotFound = errors.New("configuration object not found")

// ErrResourceRunning indicates that crmsh refused to delete an active resource.
var ErrResourceRunning = errors.New("resource is running")

// ConfigureDelete removes an existing object of the requested type using crmsh.
// crmsh applies its usual checks and handles references to the deleted object.
func ConfigureDelete(ctx context.Context, kind, id string) error {
	if err := validateIdentifiers(id); err != nil {
		return invalidDefinition(err)
	}
	element, ok := map[string]string{
		"location": "rsc_location", "colocation": "rsc_colocation", "order": "rsc_order",
		"primitive": "primitive", "clone": "clone", "group": "group", "tag": "tag", "alert": "alert",
	}[kind]
	if !ok {
		return invalidDefinition(fmt.Errorf("unknown configuration object type %q", kind))
	}

	read := cibadmin.CommandRunner("cibadmin", false)
	configuration, err := read.QueryXPath(ctx, "/cib/configuration")
	if err != nil {
		return fmt.Errorf("read cluster configuration: %w", err)
	}
	decoder := xml.NewDecoder(bytes.NewReader(configuration))
	for {
		token, err := decoder.Token()
		if err == io.EOF {
			return fmt.Errorf("%w: %s %q", ErrObjectNotFound, kind, id)
		}
		if err != nil {
			return fmt.Errorf("parse cluster configuration: %w", err)
		}
		start, ok := token.(xml.StartElement)
		if !ok || start.Name.Local != element {
			continue
		}
		for _, attr := range start.Attr {
			if attr.Name.Local == "id" && attr.Value == id {
				// Match the web UI for primitives: crmsh stops the resource before deleting it.
				_, err := run(ctx, "configure", "delete", kind == "primitive", id)
				if err != nil {
					message := strings.ToLower(err.Error())
					if strings.Contains(message, "cannot delete running resources") ||
						strings.Contains(message, "is running, can't delete it") {
						return fmt.Errorf("%w: %w", ErrResourceRunning, err)
					}
				}
				return err
			}
		}
	}
}
