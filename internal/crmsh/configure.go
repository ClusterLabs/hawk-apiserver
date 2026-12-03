package crmsh

import (
	"context"
	"errors"
	"fmt"
	"strconv"
	"strings"
)

// ErrInvalidLocation identifies an invalid node-and-score location constraint.
var ErrInvalidLocation = errors.New("invalid location constraint")

// ErrInvalidConstraint identifies invalid colocation or order arguments.
var ErrInvalidConstraint = errors.New("invalid constraint")

// Location describes a score for placing a resource on a named node.
type Location struct {
	ID         string `json:"id"`
	ResourceID string `json:"resource_id"`
	Node       string `json:"node"`
	Score      string `json:"score"`
}

// ConfigureLocation applies a node-and-score location constraint.
func ConfigureLocation(ctx context.Context, location Location) error {
	score, err := locationScore(location)
	if err != nil {
		return err
	}
	_, err = run(ctx, "configure", "location", false, location.ID, location.ResourceID, score+":", location.Node)
	return err
}

func locationScore(location Location) (string, error) {
	if err := validateIdentifiers(location.ID, location.ResourceID, location.Node); err != nil {
		return "", fmt.Errorf("%w: %v", ErrInvalidLocation, err)
	}
	score, err := constraintScore(location.Score)
	if err != nil {
		return "", fmt.Errorf("%w: %v", ErrInvalidLocation, err)
	}
	return score, nil
}

func constraintScore(value string) (string, error) {
	score := strings.ToUpper(strings.TrimSpace(value))
	switch score {
	case "INFINITY", "-INFINITY":
		return score, nil
	default:
		n, err := strconv.ParseInt(score, 10, 32)
		if err != nil || n < -1000000 || n > 1000000 {
			return "", errors.New("score must be an integer between -1000000 and 1000000, INFINITY, or -INFINITY")
		}
		return strconv.FormatInt(n, 10), nil
	}
}

// Colocation describes how a resource is placed relative to another resource.
type Colocation struct {
	ID             string `json:"id"`
	ResourceID     string `json:"resource_id"`
	WithResourceID string `json:"with_resource_id"`
	Score          string `json:"score"`
}

// ConfigureColocation applies a two-resource colocation constraint.
func ConfigureColocation(ctx context.Context, colocation Colocation) error {
	if err := validateConstraintPair(colocation.ID, colocation.ResourceID, colocation.WithResourceID); err != nil {
		return err
	}
	score, err := constraintScore(colocation.Score)
	if err != nil {
		return fmt.Errorf("%w: %v", ErrInvalidConstraint, err)
	}
	_, err = run(ctx, "configure", "colocation", false, colocation.ID, score+":", colocation.ResourceID, colocation.WithResourceID)
	return err
}

// Order describes a start ordering between two resources.
type Order struct {
	ID              string `json:"id"`
	FirstResourceID string `json:"first_resource_id"`
	ThenResourceID  string `json:"then_resource_id"`
	Kind            string `json:"kind,omitempty"`
}

// ConfigureOrder applies a two-resource order constraint, mandatory by default.
func ConfigureOrder(ctx context.Context, order Order) error {
	if err := validateConstraintPair(order.ID, order.FirstResourceID, order.ThenResourceID); err != nil {
		return err
	}
	kind := strings.ToLower(strings.TrimSpace(order.Kind))
	switch kind {
	case "":
		kind = "mandatory"
	case "mandatory", "optional", "serialize":
	default:
		return fmt.Errorf("%w: kind must be Mandatory, Optional, or Serialize", ErrInvalidConstraint)
	}
	_, err := run(ctx, "configure", "order", false, order.ID, kind+":", order.FirstResourceID, order.ThenResourceID)
	return err
}

func validateConstraintPair(id, first, second string) error {
	if err := validateIdentifiers(id, first, second); err != nil {
		return fmt.Errorf("%w: %v", ErrInvalidConstraint, err)
	}
	if strings.Contains(first, ":") || strings.Contains(second, ":") {
		return fmt.Errorf("%w: resource IDs must be supplied without role or action suffixes", ErrInvalidConstraint)
	}
	if first == second {
		return fmt.Errorf("%w: two distinct resources are required", ErrInvalidConstraint)
	}
	return nil
}
