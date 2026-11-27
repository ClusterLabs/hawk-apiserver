package crmsh

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// ErrInvalidResourceDefinition identifies malformed configure arguments.
var ErrInvalidResourceDefinition = errors.New("invalid resource definition")

type Primitive struct {
	ID          string            `json:"id"`
	Agent       string            `json:"agent"`
	Params      map[string]string `json:"params,omitempty"`
	Meta        map[string]string `json:"meta,omitempty"`
	Utilization map[string]string `json:"utilization,omitempty"`
	Operations  []AgentOperation  `json:"operations,omitempty"`
}

type AgentOperation struct {
	Name       string            `json:"name"`
	Attributes map[string]string `json:"attributes"`
}

type Clone struct {
	ID              string            `json:"id"`
	ChildResourceID string            `json:"child_resource_id"`
	Meta            map[string]string `json:"meta,omitempty"`
}

type Group struct {
	ID          string            `json:"id"`
	ResourceIDs []string          `json:"resource_ids"`
	Meta        map[string]string `json:"meta,omitempty"`
}

type Tag struct {
	ID        string   `json:"id"`
	ObjectIDs []string `json:"object_ids"`
}

type Alert struct {
	ID         string            `json:"id"`
	Path       string            `json:"path"`
	Attributes map[string]string `json:"attributes,omitempty"`
	Meta       map[string]string `json:"meta,omitempty"`
	Recipients []AlertRecipient  `json:"recipients,omitempty"`
}

type AlertRecipient struct {
	Value      string            `json:"value"`
	Attributes map[string]string `json:"attributes,omitempty"`
	Meta       map[string]string `json:"meta,omitempty"`
}

type attributeSection struct {
	name   string
	values map[string]string
}

func appendSections(args []string, sections ...attributeSection) ([]string, error) {
	for _, section := range sections {
		if len(section.values) == 0 {
			continue
		}
		if section.name != "" {
			args = append(args, section.name)
		}
		names := make([]string, 0, len(section.values))
		for name := range section.values {
			names = append(names, name)
		}
		sort.Strings(names)
		for _, name := range names {
			if err := validateIdentifiers(name); err != nil {
				return nil, invalidDefinition(err)
			}
			value := section.values[name]
			if strings.ContainsAny(value, "\x00\r\n") {
				return nil, invalidDefinition(fmt.Errorf("attribute %q contains a line break or NUL", name))
			}
			args = append(args, name+"="+value)
		}
	}
	return args, nil
}

func invalidDefinition(err error) error {
	return fmt.Errorf("%w: %v", ErrInvalidResourceDefinition, err)
}

func validateResourceChildren(id string, children []string) error {
	if len(children) == 0 {
		return invalidDefinition(errors.New("at least one child or reference is required"))
	}
	if err := validateIdentifiers(id); err != nil {
		return invalidDefinition(err)
	}
	seen := map[string]bool{id: true}
	for _, child := range children {
		if err := validateIdentifiers(child); err != nil {
			return invalidDefinition(err)
		}
		if seen[child] {
			return invalidDefinition(fmt.Errorf("duplicate or self reference %q", child))
		}
		seen[child] = true
	}
	return nil
}

// ConfigurePrimitive creates a resource using an installed resource agent.
func ConfigurePrimitive(ctx context.Context, primitive Primitive) error {
	if err := validateIdentifiers(primitive.ID); err != nil {
		return invalidDefinition(err)
	}
	agentParts := strings.Split(primitive.Agent, ":")
	if len(agentParts) < 2 || len(agentParts) > 3 {
		return invalidDefinition(errors.New("agent must be class:type or class:provider:type"))
	}
	if err := validateIdentifiers(agentParts...); err != nil {
		return invalidDefinition(err)
	}
	args, err := appendSections([]string{primitive.ID, primitive.Agent},
		attributeSection{"params", primitive.Params},
		attributeSection{"meta", primitive.Meta},
		attributeSection{"utilization", primitive.Utilization})
	if err != nil {
		return err
	}
	for _, op := range primitive.Operations {
		if err := validateIdentifiers(op.Name); err != nil {
			return invalidDefinition(err)
		}
		args, err = appendSections(append(args, "op", op.Name), attributeSection{values: op.Attributes})
		if err != nil {
			return err
		}
	}
	_, err = run(ctx, "configure", "primitive", false, args...)
	return err
}

// ConfigureClone wraps a primitive or group in a clone.
func ConfigureClone(ctx context.Context, clone Clone) error {
	if err := validateResourceChildren(clone.ID, []string{clone.ChildResourceID}); err != nil {
		return err
	}
	args, err := appendSections([]string{clone.ID, clone.ChildResourceID}, attributeSection{"meta", clone.Meta})
	if err != nil {
		return err
	}
	_, err = run(ctx, "configure", "clone", false, args...)
	return err
}

// ConfigureGroup creates a group in the supplied resource order.
func ConfigureGroup(ctx context.Context, group Group) error {
	if err := validateResourceChildren(group.ID, group.ResourceIDs); err != nil {
		return err
	}
	args, err := appendSections(append([]string{group.ID}, group.ResourceIDs...), attributeSection{"meta", group.Meta})
	if err != nil {
		return err
	}
	_, err = run(ctx, "configure", "group", false, args...)
	return err
}

// ConfigureTag creates a named set of CIB object references.
func ConfigureTag(ctx context.Context, tag Tag) error {
	if err := validateResourceChildren(tag.ID, tag.ObjectIDs); err != nil {
		return err
	}
	_, err := run(ctx, "configure", "tag", false, append([]string{tag.ID}, tag.ObjectIDs...)...)
	return err
}

// ConfigureAlert registers an installed alert agent and its recipients.
func ConfigureAlert(ctx context.Context, alert Alert) error {
	if err := validateIdentifiers(alert.ID); err != nil {
		return invalidDefinition(err)
	}
	if !filepath.IsAbs(alert.Path) || strings.ContainsAny(alert.Path, "\x00\r\n") {
		return invalidDefinition(errors.New("alert path must be absolute"))
	}
	info, err := os.Stat(alert.Path)
	if err != nil || !info.Mode().IsRegular() || info.Mode().Perm()&0111 == 0 {
		return invalidDefinition(errors.New("alert path must identify an existing executable file"))
	}
	args, err := appendSections([]string{alert.ID, alert.Path},
		attributeSection{"attributes", alert.Attributes}, attributeSection{"meta", alert.Meta})
	if err != nil {
		return err
	}
	for _, recipient := range alert.Recipients {
		if strings.TrimSpace(recipient.Value) == "" || strings.ContainsAny(recipient.Value, "\x00\r\n") {
			return invalidDefinition(errors.New("alert recipient must have a single-line value"))
		}
		args, err = appendSections(append(args, "to", "{", recipient.Value),
			attributeSection{"attributes", recipient.Attributes}, attributeSection{"meta", recipient.Meta})
		if err != nil {
			return err
		}
		args = append(args, "}")
	}
	_, err = run(ctx, "configure", "alert", false, args...)
	return err
}
